-- Accounts and refresh tokens.
-- documents/chunks/conversations keep a plain TEXT user_id (the users.id as text); there is no
-- foreign key because data created before accounts existed uses free-form ids.

CREATE TABLE users (
    id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    email         TEXT        NOT NULL,
    name          TEXT,
    password_hash TEXT        NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- "Naveen@x.com" and "naveen@x.com" are the same account.
CREATE UNIQUE INDEX users_email_key ON users (lower(email));

-- Only a SHA-256 of each refresh token is stored, so a database leak does not leak live sessions.
CREATE TABLE refresh_tokens (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT        NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_refresh_tokens_user ON refresh_tokens (user_id);
