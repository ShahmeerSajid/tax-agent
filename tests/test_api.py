"""
These tests check the web layer in backend/api.py without calling Gemini: the
real assistant is replaced by a fake one. They check that /health answers,
/chat returns an answer and a session id, the same session id keeps the
history, a too-long or empty question is refused, an error gives a short 503
message, and DELETE forgets a session. Run them with pytest tests/test_api.py.
"""

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from backend import api


# A fake ask(): answers with how many messages the history already had and
# adds the question and answer to the history, like the real one.
def fake_ask(agent, history, question):
    answer = f"seen {len(history)}"
    new_history = history + [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
    return answer, [{"name": "list_available_tax_years", "args": {}, "id": "x"}], new_history, []


# Like fake_ask, but the tool call carries its result, as the real assistant now does.
def fake_ask_with_result(agent, history, question):
    call = {"name": "calculate_income_tax", "args": {"income": 90000}, "id": "y", "result": {"total_tax": 1.5}}
    return "answer", [call], history, []


# Replaces the agent and ask() with fakes and starts with no sessions.
@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api.user_agent, "ask", fake_ask)
    monkeypatch.setattr(api, "get_agent", lambda: None)
    api._sessions.clear()
    return TestClient(api.app)


# /health says the server is running.
def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


# The first question creates a session; sending the id back keeps the history.
def test_chat_keeps_history(client):
    first = client.post("/chat", json={"message": "hi"}).json()
    assert first["answer"] == "seen 0" and first["session_id"]
    assert first["tool_calls"] == [{"name": "list_available_tax_years", "args": {}, "result": None}]
    second = client.post("/chat", json={"message": "again", "session_id": first["session_id"]}).json()
    assert second["answer"] == "seen 2" and second["session_id"] == first["session_id"]


# Empty and too-long questions are refused before reaching the assistant.
def test_bad_questions(client):
    assert client.post("/chat", json={"message": ""}).status_code == 422
    assert client.post("/chat", json={"message": "x" * 2001}).status_code == 422


# If the assistant fails, the user gets a short 503 message with no details.
def test_error_is_hidden(client, monkeypatch):
    def broken(*args):
        raise RuntimeError("secret detail")
    monkeypatch.setattr(api.user_agent, "ask", broken)
    response = client.post("/chat", json={"message": "hi"})
    assert response.status_code == 503 and "secret" not in response.text


# DELETE forgets a session, so the next question starts a new one.
def test_forget(client):
    sid = client.post("/chat", json={"message": "hi"}).json()["session_id"]
    client.delete(f"/chat/{sid}")
    again = client.post("/chat", json={"message": "hi", "session_id": sid}).json()
    assert again["session_id"] != sid and again["answer"] == "seen 0"


# /tax-years lists usable years, draft years and a default that is usable.
def test_tax_years(client):
    body = client.get("/tax-years").json()
    assert body["default_year"] in body["available_years"]
    assert not set(body["available_years"]) & set(body["draft_years"])


# The tool's result is passed through to the website, and the call id is not.
def test_tool_result_passed_through(client, monkeypatch):
    monkeypatch.setattr(api.user_agent, "ask", fake_ask_with_result)
    body = client.post("/chat", json={"message": "tax?"}).json()
    assert body["tool_calls"] == [{"name": "calculate_income_tax", "args": {"income": 90000}, "result": {"total_tax": 1.5}}]


# A non-default tax year is added to the question the assistant reads; the
# default year, or no year, leaves the question as typed.
def test_with_year():
    from backend.years import default_year
    assert api.with_year("my tax?", None) == "my tax?"
    assert api.with_year("my tax?", default_year()) == "my tax?"
    assert api.with_year("my tax?", 2031).startswith("(Tax year selected in the app: 2031)")
