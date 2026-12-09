
-- Migration 002: Create secure Keycloak authentication sessions.
-- Browser session IDs are stored only as SHA-256 hashes.
-- Access and refresh tokens are encrypted by the application.

CREATE TABLE IF NOT EXISTS public.auth_sessions (
    session_id_hash CHAR(64) NOT NULL,
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    client_id VARCHAR(128) NOT NULL,

    access_token_ciphertext BYTEA NOT NULL,
    refresh_token_ciphertext BYTEA NOT NULL,

    access_token_expires_at TIMESTAMPTZ NOT NULL,
    refresh_token_expires_at TIMESTAMPTZ NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMPTZ,

    CONSTRAINT pk_auth_sessions
        PRIMARY KEY (session_id_hash),

    CONSTRAINT ck_auth_sessions_hash
        CHECK (session_id_hash ~ '^[0-9a-f]{64}$'),

    CONSTRAINT ck_auth_sessions_issuer
        CHECK (LENGTH(BTRIM(issuer)) > 0),

    CONSTRAINT ck_auth_sessions_subject
        CHECK (LENGTH(BTRIM(subject)) > 0),

    CONSTRAINT ck_auth_sessions_client
        CHECK (LENGTH(BTRIM(client_id)) > 0),

    CONSTRAINT ck_auth_sessions_access_ciphertext
        CHECK (OCTET_LENGTH(access_token_ciphertext) > 0),

    CONSTRAINT ck_auth_sessions_refresh_ciphertext
        CHECK (OCTET_LENGTH(refresh_token_ciphertext) > 0)
);

CREATE INDEX IF NOT EXISTS idx_auth_sessions_expiry
    ON public.auth_sessions (refresh_token_expires_at);

CREATE INDEX IF NOT EXISTS idx_auth_sessions_subject
    ON public.auth_sessions (issuer, subject);

-- Runtime needs access only to authentication session records.
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.auth_sessions
TO coldchain_runtime;
