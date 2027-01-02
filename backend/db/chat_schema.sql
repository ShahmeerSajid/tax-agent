-- Chat history tables for Ratios (step 1 of saved chats).
--
-- users:         one row per person who signs in with Google. We keep only
--                what we need: Google's permanent id for them ("sub"), their
--                email and name. No passwords and no Google tokens are stored.
-- conversations: one row per chat. It belongs to one user, has a short title
--                (shown in "Recent chats") and the tax year it was asked about.
-- messages:      the questions and answers in a chat, in order. For answers we
--                also keep which tools were called, so a saved answer still
--                shows how it was calculated.
--
-- ON DELETE CASCADE means: deleting a chat deletes its messages, and deleting a
-- user deletes all their chats. So "Delete chat" really removes the data.
--
-- Every statement uses IF NOT EXISTS, so running this file twice is safe.

CREATE TABLE IF NOT EXISTS users (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    google_sub    text NOT NULL UNIQUE,
    email         text NOT NULL,
    name          text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_seen_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversations (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
    tax_year    integer,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- Makes "this user's chats, newest first" (the sidebar list) fast.
CREATE INDEX IF NOT EXISTS conversations_user_recent
    ON conversations (user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id  uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role             text NOT NULL CHECK (role IN ('user', 'assistant')),
    content          text NOT NULL CHECK (char_length(content) <= 20000),
    tool_calls       jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- Makes "all messages of one chat, in order" fast.
CREATE INDEX IF NOT EXISTS messages_conversation_order
    ON messages (conversation_id, id);
