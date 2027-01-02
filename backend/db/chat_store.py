"""
This file saves and reads signed-in users' chats in the Neon database (the
users, conversations and messages tables made by create_chat_tables.py). The
API calls these functions; nothing else touches the chat tables.

Every function that reads or deletes a chat takes the user's id and puts it in
the SQL WHERE clause, so a user can only ever see or delete their own chats,
even if someone guesses another chat's id. All values go into the SQL as
parameters (%s), never pasted into the text, which blocks SQL injection.

We need this so chats survive server restarts and show up in "Recent chats" on
any device. Guests (not signed in) are not saved here at all.
"""

import json
import os

from dotenv import load_dotenv

load_dotenv()

TITLE_LENGTH = 60
MAX_CONTENT = 20000


# Opens a connection to Neon using DATABASE_URL from .env. psycopg is imported
# here, not at the top, so the small helpers below can be tested without it.
def connect():
    import psycopg

    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set in .env")
    return psycopg.connect(url)


# Makes a short chat title from the first question: spaces tidied, cut at a
# word boundary to about 60 characters, with "…" when it was cut.
def make_title(question):
    text = " ".join(str(question).split()) or "New chat"
    if len(text) <= TITLE_LENGTH:
        return text
    cut = text[:TITLE_LENGTH].rsplit(" ", 1)[0] or text[:TITLE_LENGTH]
    return cut.rstrip(",.;:") + "…"


# Turns saved messages into the history format the assistant expects:
# a list of {"role": "user" or "assistant", "content": text}.
def history_for_agent(messages):
    return [{"role": m["role"], "content": m["content"]} for m in messages]


# Finds the user by their Google id, or creates them the first time they sign
# in. Also refreshes their email, name and last-seen time. Returns their id.
def get_or_create_user(conn, google_sub, email, name=None):
    row = conn.execute(
        """
        INSERT INTO users (google_sub, email, name)
        VALUES (%s, %s, %s)
        ON CONFLICT (google_sub) DO UPDATE
            SET email = EXCLUDED.email, name = EXCLUDED.name, last_seen_at = now()
        RETURNING id
        """,
        (google_sub, email, name),
    ).fetchone()
    return str(row[0])


# Creates a new chat for a user and returns its id.
def create_conversation(conn, user_id, title, tax_year=None):
    row = conn.execute(
        "INSERT INTO conversations (user_id, title, tax_year) VALUES (%s, %s, %s) RETURNING id",
        (user_id, make_title(title), tax_year),
    ).fetchone()
    return str(row[0])


# Adds one message (a question or an answer) to a chat and moves the chat to
# the top of the user's Recent chats. Very long text is cut to fit the table.
def add_message(conn, conversation_id, role, content, tool_calls=None):
    conn.execute(
        "INSERT INTO messages (conversation_id, role, content, tool_calls) VALUES (%s, %s, %s, %s::jsonb)",
        (conversation_id, role, str(content)[:MAX_CONTENT], json.dumps(tool_calls or [])),
    )
    conn.execute("UPDATE conversations SET updated_at = now() WHERE id = %s", (conversation_id,))


# Lists a user's chats, newest first (the sidebar), with id, title, tax year
# and when each was last used.
def list_conversations(conn, user_id, limit=50):
    rows = conn.execute(
        """
        SELECT id, title, tax_year, updated_at FROM conversations
        WHERE user_id = %s ORDER BY updated_at DESC LIMIT %s
        """,
        (user_id, limit),
    ).fetchall()
    return [
        {"id": str(r[0]), "title": r[1], "tax_year": r[2], "updated_at": r[3].isoformat()}
        for r in rows
    ]


# Returns one chat with all its messages in order, or None when the chat does
# not exist or belongs to someone else (both look the same, on purpose).
def get_conversation(conn, user_id, conversation_id):
    row = conn.execute(
        "SELECT id, title, tax_year FROM conversations WHERE id = %s AND user_id = %s",
        (conversation_id, user_id),
    ).fetchone()
    if row is None:
        return None
    messages = conn.execute(
        "SELECT role, content, tool_calls, created_at FROM messages WHERE conversation_id = %s ORDER BY id",
        (conversation_id,),
    ).fetchall()
    return {
        "id": str(row[0]),
        "title": row[1],
        "tax_year": row[2],
        "messages": [
            {"role": m[0], "content": m[1], "tool_calls": m[2], "created_at": m[3].isoformat()}
            for m in messages
        ],
    }


# Deletes one of the user's chats (its messages go with it). Returns True if a
# chat was deleted, False if there was none of theirs with that id.
def delete_conversation(conn, user_id, conversation_id):
    cur = conn.execute(
        "DELETE FROM conversations WHERE id = %s AND user_id = %s",
        (conversation_id, user_id),
    )
    return cur.rowcount > 0
