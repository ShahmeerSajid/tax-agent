"""
This file puts the chat assistant on the web with FastAPI. A website (later our
Next.js frontend) sends a question to POST /chat and gets the answer back as
JSON. It is the same assistant as the terminal chat (backend/Agents/user_agent.py):
same tools, same guardrails, same disclaimer. This file only adds the web layer.

How a conversation is remembered: the first /chat call has no session_id, so
we create one and return it. The website sends that id with every next
question, and we keep that conversation's history in memory on the server, so
the assistant remembers earlier questions. History is kept in memory only (it
is lost when the server restarts) and old sessions are dropped when there are
too many. DELETE /chat/{session_id} forgets a conversation.

Safety: questions are limited in length, only the website addresses listed in
FRONTEND_ORIGINS (in .env, default http://localhost:3000) may call the API from
a browser, and error details are not sent back to the user. The Gemini key
stays in .env and never leaves the server.

Run it with: uvicorn backend.api:app --reload
Then open http://127.0.0.1:8000/docs to try it in the browser.
"""

import os
import uuid
from collections import OrderedDict
from threading import Lock

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.Agents import user_agent

load_dotenv()

MAX_QUESTION_LENGTH = 2000
MAX_SESSIONS = 200
MAX_HISTORY_MESSAGES = 60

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


# What the website sends: the question, and the session id from the previous
# answer (none for the first question).
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    session_id: str | None = None


# What the website gets back: the answer (disclaimer included), the session id
# to send next time, the tools the assistant called (name and inputs) and any
# guardrail notes.
class ChatResponse(BaseModel):
    answer: str
    session_id: str
    tool_calls: list[dict]
    guardrail_notes: list[str]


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


# Returns the history for a session id. An unknown or missing id starts a new
# conversation with a fresh random id. The oldest session is dropped when
# there are more than MAX_SESSIONS.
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


# Saves a session's new history, keeping only the last MAX_HISTORY_MESSAGES
# messages so a long chat does not grow forever.
def save_session(session_id, history):
    with _lock:
        _sessions[session_id] = list(history)[-MAX_HISTORY_MESSAGES:]
        _sessions.move_to_end(session_id)


# Health check: tells you the server is running and which tax year is the
# default. Useful for the frontend and for deployment checks.
@app.get("/health")
def health():
    from backend.years import default_year
    return {"status": "ok", "default_tax_year": default_year()}


# The chat endpoint: runs one question through the assistant (tools,
# guardrails, retry, disclaimer) with the session's history, saves the new
# history and returns the answer. Errors give a short message, no details.
@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    session_id, history = get_session(request.session_id)
    try:
        answer, tool_calls, new_history, problems = user_agent.ask(
            get_agent(), history, request.message.strip()
        )
    except Exception:
        raise HTTPException(status_code=503, detail="The assistant is not available right now. Please try again.")
    save_session(session_id, new_history)
    calls = [{"name": c.get("name"), "args": c.get("args", {})} for c in tool_calls]
    return ChatResponse(answer=answer, session_id=session_id, tool_calls=calls, guardrail_notes=problems)


# Forgets one conversation (for a "new chat" button).
@app.delete("/chat/{session_id}")
def forget(session_id: str):
    with _lock:
        _sessions.pop(session_id, None)
    return {"status": "forgotten"}
