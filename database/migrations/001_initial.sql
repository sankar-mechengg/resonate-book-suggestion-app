-- Resonate: initial schema (SQLite).
-- Timestamps are UTC epoch seconds. JSON columns hold UTF-8 JSON text.

CREATE TABLE users (
    id                   TEXT PRIMARY KEY,
    name                 TEXT NOT NULL,
    email                TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash        TEXT NOT NULL,
    must_change_password INTEGER NOT NULL DEFAULT 0,
    disabled             INTEGER NOT NULL DEFAULT 0,
    -- when the reader accepted that the experimenter can read conversations
    consent_at           REAL NOT NULL,
    created_at           REAL NOT NULL,
    last_seen_at         REAL
);

-- Login sessions. Only a SHA-256 of the cookie token is stored.
CREATE TABLE sessions (
    token_hash  TEXT PRIMARY KEY,
    kind        TEXT NOT NULL CHECK (kind IN ('reader', 'experimenter')),
    user_id     TEXT REFERENCES users(id) ON DELETE CASCADE,
    -- ties an experimenter session to the credentials it was opened with
    fingerprint TEXT,
    created_at  REAL NOT NULL,
    expires_at  REAL NOT NULL
);
CREATE INDEX idx_sessions_user ON sessions(user_id);

-- Failed sign-in / sign-up attempts, used for throttling.
CREATE TABLE auth_attempts (
    id         INTEGER PRIMARY KEY,
    bucket     TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX idx_attempts_bucket ON auth_attempts(bucket, created_at);

CREATE TABLE conversations (
    id            TEXT PRIMARY KEY,
    user_id       TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title         TEXT NOT NULL,
    intake        TEXT NOT NULL,
    -- 1 once the guide has heard enough to look for books
    ready         INTEGER NOT NULL DEFAULT 0,
    -- none -> active (support shown, books paused) -> acknowledged
    support_state TEXT NOT NULL DEFAULT 'none'
                  CHECK (support_state IN ('none', 'active', 'acknowledged')),
    created_at    REAL NOT NULL,
    updated_at    REAL NOT NULL
);
CREATE INDEX idx_conversations_user ON conversations(user_id, updated_at DESC);

CREATE TABLE messages (
    id              INTEGER PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT NOT NULL,
    quick_replies   TEXT NOT NULL DEFAULT '[]',
    created_at      REAL NOT NULL
);
CREATE INDEX idx_messages_conversation ON messages(conversation_id, id);

-- One run of the book search. Runs in the background; the app polls it.
CREATE TABLE recommendation_sets (
    id              TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_id         TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status          TEXT NOT NULL CHECK (status IN ('running', 'done', 'failed')),
    stage           TEXT NOT NULL,
    feedback        TEXT,
    portrait        TEXT,
    error           TEXT,
    is_demo         INTEGER NOT NULL DEFAULT 0,
    created_at      REAL NOT NULL,
    finished_at     REAL
);
CREATE INDEX idx_sets_conversation ON recommendation_sets(conversation_id, created_at DESC);

CREATE TABLE recommended_books (
    id         TEXT PRIMARY KEY,
    set_id     TEXT NOT NULL REFERENCES recommendation_sets(id) ON DELETE CASCADE,
    position   INTEGER NOT NULL,
    data       TEXT NOT NULL,
    -- 0 once the reader has swapped it for another
    active     INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL
);
CREATE INDEX idx_books_set ON recommended_books(set_id, position);

CREATE TABLE swaps (
    id          TEXT PRIMARY KEY,
    set_id      TEXT NOT NULL REFERENCES recommendation_sets(id) ON DELETE CASCADE,
    book_id     TEXT NOT NULL REFERENCES recommended_books(id) ON DELETE CASCADE,
    reason      TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('running', 'done', 'failed')),
    error       TEXT,
    created_at  REAL NOT NULL,
    finished_at REAL
);
CREATE INDEX idx_swaps_set ON swaps(set_id, created_at DESC);

CREATE TABLE reading_list (
    id         TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    book_key   TEXT NOT NULL,
    data       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'want'
               CHECK (status IN ('want', 'reading', 'finished')),
    created_at REAL NOT NULL,
    UNIQUE (user_id, book_key)
);

-- Public links. They expose book facts only, never the conversation.
CREATE TABLE share_links (
    token      TEXT PRIMARY KEY,
    set_id     TEXT NOT NULL UNIQUE REFERENCES recommendation_sets(id) ON DELETE CASCADE,
    user_id    TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at REAL NOT NULL
);

-- What counts towards daily limits. Kept separate from messages so that
-- deleting a conversation does not reset the limit.
CREATE TABLE usage_events (
    id         INTEGER PRIMARY KEY,
    user_id    TEXT REFERENCES users(id) ON DELETE SET NULL,
    kind       TEXT NOT NULL CHECK (kind IN ('message', 'search', 'swap')),
    created_at REAL NOT NULL
);
CREATE INDEX idx_usage_user ON usage_events(user_id, kind, created_at);
CREATE INDEX idx_usage_kind ON usage_events(kind, created_at);

-- One row per call to an AI provider, including failed ones.
CREATE TABLE ai_calls (
    id              INTEGER PRIMARY KEY,
    created_at      REAL NOT NULL,
    user_id         TEXT REFERENCES users(id) ON DELETE SET NULL,
    task            TEXT NOT NULL,
    provider        TEXT NOT NULL,
    model           TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('ok', 'error')),
    error           TEXT,
    -- 0 = first choice, 1 = first fallback, ...
    fallback_index  INTEGER NOT NULL DEFAULT 0,
    input_tokens    INTEGER NOT NULL DEFAULT 0,
    output_tokens   INTEGER NOT NULL DEFAULT 0,
    web_searches    INTEGER NOT NULL DEFAULT 0,
    cost_usd        REAL NOT NULL DEFAULT 0,
    -- 'reported' by the provider, 'listed' price, or 'assumed' for unknown models
    cost_basis      TEXT NOT NULL DEFAULT 'listed',
    latency_ms      INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_ai_calls_time ON ai_calls(created_at DESC);

CREATE TABLE settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at REAL NOT NULL
);

-- Console overrides for API keys and the sign-up key, encrypted with APP_SECRET.
CREATE TABLE secrets (
    key        TEXT PRIMARY KEY,
    ciphertext TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE prompt_versions (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    body       TEXT NOT NULL,
    active     INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE INDEX idx_prompts_name ON prompt_versions(name, id DESC);

CREATE TABLE comparisons (
    id          TEXT PRIMARY KEY,
    profile     TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('running', 'done')),
    results     TEXT NOT NULL,
    created_at  REAL NOT NULL,
    finished_at REAL
);

-- Library catalogue lookups (Open Library / Google Books).
CREATE TABLE book_cache (
    key        TEXT PRIMARY KEY,
    data       TEXT NOT NULL,
    created_at REAL NOT NULL
);
