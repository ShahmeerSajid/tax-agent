"""
This file creates the chat history tables (users, conversations, messages) in
the Neon database by running backend/db/chat_schema.sql, then prints the tables
and their columns so you can see they exist. It reads the database address from
DATABASE_URL in .env, like the rest of the project.

We need it because saved chats (Google sign-in + Recent chats) store each
signed-in user's conversations in Neon. The SQL file only uses
"CREATE ... IF NOT EXISTS", so running this script again is safe: it never
deletes or changes existing data.

Run it from the project folder with:
    python -m backend.db.create_chat_tables
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

SCHEMA_PATH = Path(__file__).with_name("chat_schema.sql")
TABLES = ("users", "conversations", "messages")


# Runs the whole chat_schema.sql file in one transaction: either every table
# and index is created, or (if anything fails) nothing is changed.
def create_tables(conn):
    conn.execute(SCHEMA_PATH.read_text())
    conn.commit()


# Returns {table name: [column names in order]} for the three chat tables, read
# from the database itself, so you can check what was really created.
def describe_tables(conn):
    rows = conn.execute(
        """
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = ANY(%s)
        ORDER BY table_name, ordinal_position
        """,
        (list(TABLES),),
    ).fetchall()
    found = {}
    for table, column in rows:
        found.setdefault(table, []).append(column)
    return found


# Connects to Neon, creates the tables and prints each one with its columns.
def main():
    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set in .env")
    with psycopg.connect(url) as conn:
        create_tables(conn)
        found = describe_tables(conn)
    for table in TABLES:
        columns = found.get(table)
        status = ", ".join(columns) if columns else "MISSING"
        print(f"{table}: {status}")


if __name__ == "__main__":
    main()
