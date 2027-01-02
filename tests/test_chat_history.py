"""
These tests check saved chats without a real database or Gemini. A small fake
chat store (kept in memory) replaces backend/db/chat_store.py's database
functions, and a fake assistant replaces Gemini. They check the helpers
(titles, history), that guests are not saved, that a signed-in user's chat is
saved and continued, that one user cannot open or delete another user's chat,
and that a wrong key is refused. Run them with pytest tests/test_chat_history.py.
"""

from contextlib import contextmanager

import pytest

from backend.db import chat_store

KEY = "test-internal-key"


# Short titles stay as they are; long ones are cut at a word with "…".
def test_make_title():
    assert chat_store.make_title("  What is   my tax? ") == "What is my tax?"
    long = "How much will I take home on a ninety thousand dollar salary in Ontario this year"
    title = chat_store.make_title(long)
    assert title.endswith("…") and len(title) <= 61 and " " in title


# Saved messages become the assistant's role/content history.
def test_history_for_agent():
    msgs = [{"role": "user", "content": "hi", "tool_calls": []}, {"role": "assistant", "content": "hello", "tool_calls": []}]
    assert chat_store.history_for_agent(msgs) == [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]


# --- API tests (need FastAPI installed) ---


# An in-memory stand-in for the chat tables, with the same functions as
# chat_store. Chats are only returned to the user who owns them.
class FakeStore:
    def __init__(self):
        self.users, self.chats, self.next_id = {}, {}, 1

    @contextmanager
    def connect(self):
        yield None

    def get_or_create_user(self, conn, sub, email, name=None):
        return self.users.setdefault(sub, f"user-{len(self.users) + 1}")

    def create_conversation(self, conn, user_id, title, tax_year=None):
        cid = f"00000000-0000-0000-0000-{self.next_id:012d}"
        self.next_id += 1
        self.chats[cid] = {"id": cid, "user": user_id, "title": chat_store.make_title(title), "tax_year": tax_year, "messages": []}
        return cid

    def add_message(self, conn, cid, role, content, tool_calls=None):
        self.chats[cid]["messages"].append({"role": role, "content": content, "tool_calls": tool_calls or []})

    def list_conversations(self, conn, user_id, limit=50):
        return [{"id": c["id"], "title": c["title"]} for c in self.chats.values() if c["user"] == user_id]

    def get_conversation(self, conn, user_id, cid):
        c = self.chats.get(cid)
        return c if c and c["user"] == user_id else None

    def delete_conversation(self, conn, user_id, cid):
        if self.get_conversation(conn, user_id, cid) is None:
            return False
        del self.chats[cid]
        return True

    history_for_agent = staticmethod(chat_store.history_for_agent)


# A fake ask(): answers with how many messages the history already had.
def fake_ask(agent, history, question):
    answer = f"seen {len(history)}"
    return answer, [{"name": "calculate_income_tax", "args": {"income": 1}}], history + [question, answer], []


# The app with the fake store and fake assistant, plus the internal key set.
@pytest.fixture
def setup(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from backend import api

    store = FakeStore()
    monkeypatch.setattr(api, "chat_store", store)
    monkeypatch.setattr(api.user_agent, "ask", fake_ask)
    monkeypatch.setattr(api, "get_agent", lambda: None)
    monkeypatch.setenv("INTERNAL_API_KEY", KEY)
    return TestClient(api.app), store


# Headers the Next.js server would send for a signed-in user.
def signed_in(sub="google-1", email="a@example.com"):
    return {"X-Internal-Key": KEY, "X-User-Sub": sub, "X-User-Email": email, "X-User-Name": "A"}


# Guests get a session_id and nothing is saved.
def test_guest_not_saved(setup):
    client, store = setup
    body = client.post("/chat", json={"message": "hi"}).json()
    assert body["session_id"] and body["conversation_id"] is None and not body["saved"]
    assert store.chats == {}


# A signed-in user's chat is saved, continued, listed, opened and deleted.
def test_signed_in_flow(setup):
    client, store = setup
    first = client.post("/chat", json={"message": "What is my tax?"}, headers=signed_in()).json()
    assert first["saved"] and first["conversation_id"]
    cid = first["conversation_id"]
    second = client.post("/chat", json={"message": "and in BC?", "conversation_id": cid}, headers=signed_in()).json()
    assert second["answer"] == "seen 2"
    assert len(store.chats[cid]["messages"]) == 4
    assert client.get("/conversations", headers=signed_in()).json()["conversations"][0]["title"] == "What is my tax?"
    assert len(client.get(f"/conversations/{cid}", headers=signed_in()).json()["messages"]) == 4
    assert client.delete(f"/conversations/{cid}", headers=signed_in()).status_code == 200
    assert store.chats == {}


# Another user cannot open, continue or delete someone else's chat.
def test_other_user_blocked(setup):
    client, _ = setup
    cid = client.post("/chat", json={"message": "mine"}, headers=signed_in()).json()["conversation_id"]
    other = signed_in(sub="google-2", email="b@example.com")
    assert client.get(f"/conversations/{cid}", headers=other).status_code == 404
    assert client.delete(f"/conversations/{cid}", headers=other).status_code == 404
    assert client.post("/chat", json={"message": "x", "conversation_id": cid}, headers=other).status_code == 404


# A wrong key, or user headers without a key, are refused; guests cannot list chats.
def test_bad_key_refused(setup):
    client, _ = setup
    bad = {**signed_in(), "X-Internal-Key": "wrong"}
    assert client.post("/chat", json={"message": "hi"}, headers=bad).status_code == 401
    assert client.post("/chat", json={"message": "hi"}, headers={"X-User-Sub": "x", "X-User-Email": "e"}).status_code == 401
    assert client.get("/conversations").status_code == 401
