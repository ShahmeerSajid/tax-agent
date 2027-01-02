"""
This file puts the chat assistant on the web with FastAPI. A website (our
Next.js frontend) sends a question to POST /chat and gets the answer back as
JSON. It is the same assistant as the terminal chat (backend/Agents/user_agent.py):
same tools, same guardrails, same disclaimer. This file only adds the web layer.

Two kinds of visitors:
- Guests (not signed in): the conversation is kept in server memory only, with
  a session_id, exactly as before. Nothing is saved, and it is lost when the
  server restarts.
- Signed-in users: every question and answer is saved in Neon (through
  backend/db/chat_store.py) under a conversation_id, so it appears in "Recent
  chats" on any device. GET /conversations lists them, GET /conversations/{id}
  opens one, and DELETE /conversations/{id} deletes it.

How we know who is signed in: the browser never talks to this API directly.
The Next.js server signs the user in with Google, then calls this API with a
secret key (X-Internal-Key, the same INTERNAL_API_KEY in both .env files) and
the user's Google id, email and name in headers. We trust those headers only
when the key matches; a wrong key is refused. Without INTERNAL_API_KEY set,
everyone is treated as a guest.

Safety: questions are limited in length, only FRONTEND_ORIGINS may call the API
from a browser, error details are not sent back, and a user can only read or
delete their own chats. The Gemini key stays in .env and never leaves the server.

Run it with: uvicorn backend.api:app --reload
Then open http://127.0.0.1:8000/docs to try it in the browser.
"""

import hmac
import os
import uuid
from collections import OrderedDict
from threading import Lock
from urllib.parse import unquote

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.Agents import user_agent
from backend.db import chat_store

load_dotenv()

MAX_QUESTION_LENGTH = 2000
MAX_SESSIONS = 200
MAX_HISTORY_MESSAGES = 60
UNAVAILABLE = "The assistant is not available right now. Please try again."
HISTORY_UNAVAILABLE = "Saved chats are not available right now. Please try again."

app = FastAPI(title="Ratios tax assistant API")


# Reads the website addresses allowed to call this API from a browser, from
# FRONTEND_ORIGINS in .env (comma separated). Default: the local Next.js app.
def allowed_origins():
    raw = os.getenv("FRONTEND_ORIGINS", "http://localhost:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


# What the website sends: the question, plus the session_id (guests) or the
# conversation_id (signed-in users) from the previous answer (none for a new
# chat), and the tax year chosen in the year picker (optional).
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    session_id: str | None = None
    conversation_id: uuid.UUID | None = None
    tax_year: int | None = Field(default=None, ge=1990, le=2100)


# What the website gets back: the answer (disclaimer included), the id to send
# next time (session_id for guests, conversation_id for signed-in users), the
# tools called (name, inputs and result), guardrail notes, and whether it was
# saved.
class ChatResponse(BaseModel):
    answer: str
    session_id: str | None = None
    conversation_id: str | None = None
    tool_calls: list[dict]
    guardrail_notes: list[str]
    saved: bool = False


_agent = None
_sessions = OrderedDict()
_lock = Lock()


# Builds the agent the first time it is needed and reuses it after, so the
# server starts fast and does not rebuild the agent for every question.
def get_agent():
    global _agent
    if _agent is None:
        _agent = user_agent.build_agent()
    return _agent


# Returns the history for a guest session id. An unknown or missing id starts
# a new conversation with a fresh random id. The oldest session is dropped
# when there are more than MAX_SESSIONS.
def get_session(session_id):
    with _lock:
        if session_id and session_id in _sessions:
            _sessions.move_to_end(session_id)
            return session_id, _sessions[session_id]
        new_id = uuid.uuid4().hex
        _sessions[new_id] = []
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
        return new_id, []


# Saves a guest session's new history, keeping only the last
# MAX_HISTORY_MESSAGES messages so a long chat does not grow forever.
def save_session(session_id, history):
    with _lock:
        _sessions[session_id] = list(history)[-MAX_HISTORY_MESSAGES:]
        _sessions.move_to_end(session_id)


# Works out who is calling. Returns None for a guest, or the user's Google id,
# email and name when the request carries the right X-Internal-Key. A wrong key,
# or user headers without a key, is refused with 401. The name arrives
# URL-encoded (so names with accents fit in a header) and is decoded here.
def current_user(request: Request):
    expected = os.getenv("INTERNAL_API_KEY", "")
    sent_key = request.headers.get("x-internal-key")
    sub = request.headers.get("x-user-sub")
    if not sent_key and not sub:
        return None
    if not expected or not sent_key or not hmac.compare_digest(sent_key, expected):
        raise HTTPException(status_code=401, detail="Not authorized")
    email = request.headers.get("x-user-email")
    if not sub or not email:
        raise HTTPException(status_code=401, detail="Missing user details")
    name = unquote(request.headers.get("x-user-name") or "") or None
    return {"sub": sub, "email": email, "name": name}


# Like current_user, but guests are refused: used by the saved-chat endpoints.
def require_user(user=Depends(current_user)):
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to see saved chats")
    return user


# Returns the signed-in user's id in our users table, creating the row the
# first time they use the app.
def user_id_for(conn, user):
    return chat_store.get_or_create_user(conn, user["sub"], user["email"], user["name"])


# Picks the tax year to store with a new chat: the year a tool was asked for,
# otherwise the default year.
def tax_year_of(tool_calls):
    from backend.years import default_year
    for call in tool_calls:
        year = (call.get("args") or {}).get("tax_year")
        if isinstance(year, int):
            return year
    return default_year()


# Adds the tax year chosen in the website's year picker to the question the
# assistant reads, when it is not the default year (the assistant already uses
# the default year when none is named). The saved question stays as typed.
def with_year(question, tax_year):
    from backend.years import default_year
    if tax_year is None or tax_year == default_year():
        return question
    return f"(Tax year selected in the app: {tax_year}) {question}"


# Runs one question through the assistant and keeps the name, inputs and
# result of each tool call (the result holds the calculator's exact numbers,
# which the website shows in the result card). Any failure gives a short 503
# message with no details.
def run_assistant(history, question):
    try:
        answer, tool_calls, new_history, problems = user_agent.ask(get_agent(), history, question)
    except Exception:
        raise HTTPException(status_code=503, detail=UNAVAILABLE)
    calls = [{"name": c.get("name"), "args": c.get("args", {}), "result": c.get("result")} for c in tool_calls]
    return answer, calls, new_history, problems


# Health check: tells you the server is running and which tax year is the
# default. Useful for the frontend and for deployment checks.
@app.get("/health")
def health():
    from backend.years import default_year
    return {"status": "ok", "default_tax_year": default_year()}


# Lists the tax years the app can answer for, the draft years that are not
# ready yet, and the default year. The website's tax year picker uses this, so
# only finalized years can be chosen.
@app.get("/tax-years")
def tax_years_list():
    from backend.tax_years import available_years
    data = available_years()
    return {
        "available_years": data["available_years"],
        "draft_years": data["draft_years_not_available_yet"],
        "default_year": data["default_year"],
    }


# The chat endpoint. Guests: history from server memory, as before. Signed-in
# users: history loaded from Neon (only their own chat, else 404), then the
# question and answer are saved. The database connection is closed while the
# assistant thinks, so a slow answer never holds a connection open. If saving
# fails, the answer is still returned with saved = false.
@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, user=Depends(current_user)):
    question = request.message.strip()
    if user is None:
        session_id, history = get_session(request.session_id)
        answer, calls, new_history, problems = run_assistant(history, with_year(question, request.tax_year))
        save_session(session_id, new_history)
        return ChatResponse(answer=answer, session_id=session_id, tool_calls=calls, guardrail_notes=problems)

    conversation_id = str(request.conversation_id) if request.conversation_id else None
    try:
        with chat_store.connect() as conn:
            user_id = user_id_for(conn, user)
            history = []
            if conversation_id:
                convo = chat_store.get_conversation(conn, user_id, conversation_id)
                if convo is None:
                    raise HTTPException(status_code=404, detail="Chat not found")
                history = chat_store.history_for_agent(convo["messages"][-MAX_HISTORY_MESSAGES:])
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail=HISTORY_UNAVAILABLE)

    answer, calls, _, problems = run_assistant(history, with_year(question, request.tax_year))

    saved = False
    try:
        with chat_store.connect() as conn:
            if not conversation_id:
                conversation_id = chat_store.create_conversation(conn, user_id, question, tax_year_of(calls))
            chat_store.add_message(conn, conversation_id, "user", question)
            chat_store.add_message(conn, conversation_id, "assistant", answer, calls)
        saved = True
    except Exception:
        pass
    return ChatResponse(
        answer=answer,
        conversation_id=conversation_id,
        tool_calls=calls,
        guardrail_notes=problems,
        saved=saved,
    )


# Lists the signed-in user's saved chats, newest first (for "Recent chats").
@app.get("/conversations")
def list_chats(user=Depends(require_user)):
    try:
        with chat_store.connect() as conn:
            return {"conversations": chat_store.list_conversations(conn, user_id_for(conn, user))}
    except Exception:
        raise HTTPException(status_code=503, detail=HISTORY_UNAVAILABLE)


# Opens one saved chat with all its messages. Someone else's chat, or a chat
# that does not exist, both give 404.
@app.get("/conversations/{conversation_id}")
def open_chat(conversation_id: uuid.UUID, user=Depends(require_user)):
    try:
        with chat_store.connect() as conn:
            convo = chat_store.get_conversation(conn, user_id_for(conn, user), str(conversation_id))
    except Exception:
        raise HTTPException(status_code=503, detail=HISTORY_UNAVAILABLE)
    if convo is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return convo


# Deletes one of the signed-in user's chats and all its messages.
@app.delete("/conversations/{conversation_id}")
def delete_chat(conversation_id: uuid.UUID, user=Depends(require_user)):
    try:
        with chat_store.connect() as conn:
            deleted = chat_store.delete_conversation(conn, user_id_for(conn, user), str(conversation_id))
    except Exception:
        raise HTTPException(status_code=503, detail=HISTORY_UNAVAILABLE)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"status": "deleted"}


# Forgets one guest conversation (for the "New chat" button when not signed in).
@app.delete("/chat/{session_id}")
def forget(session_id: str):
    with _lock:
        _sessions.pop(session_id, None)
    return {"status": "forgotten"}
