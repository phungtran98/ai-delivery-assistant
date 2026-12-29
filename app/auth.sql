-- Delivery accounts: username/password sign-in and hashed bearer tokens (W7+).
CREATE TABLE IF NOT EXISTS delivery_users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username TEXT NOT NULL UNIQUE CHECK (char_length(username) BETWEEN 3 AND 64),
    password_hash TEXT NOT NULL,
    actor_id TEXT NOT NULL CHECK (char_length(actor_id) BETWEEN 1 AND 64),
    project_id TEXT NOT NULL CHECK (project_id IN ('ALPHA', 'BETA', 'GAMMA')),
    role TEXT NOT NULL CHECK (role IN ('member', 'pm', 'admin')),
    audit_projects TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS delivery_access_tokens (
    token_sha256 CHAR(64) PRIMARY KEY CHECK (token_sha256 ~ '^[a-f0-9]{64}$'),
    user_id UUID NOT NULL REFERENCES delivery_users(user_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS delivery_access_tokens_user_id_idx ON delivery_access_tokens(user_id);