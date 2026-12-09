
-- Migration 003: Secure temporary OAuth authorization transactions.
-- State, nonce and browser-binding values are stored as SHA-256 hashes.
-- The PKCE verifier is encrypted by the application using AES-256-GCM.

CREATE TABLE IF NOT EXISTS public.auth_transactions (
    state_hash CHAR(64) NOT NULL,
    nonce_hash CHAR(64) NOT NULL,
    browser_binding_hash CHAR(64) NOT NULL,

    pkce_verifier_ciphertext BYTEA NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,

    CONSTRAINT pk_auth_transactions
        PRIMARY KEY (state_hash),

    CONSTRAINT ck_auth_transactions_state_hash
        CHECK (state_hash ~ '^[0-9a-f]{64}$'),

    CONSTRAINT ck_auth_transactions_nonce_hash
        CHECK (nonce_hash ~ '^[0-9a-f]{64}$'),

    CONSTRAINT ck_auth_transactions_binding_hash
        CHECK (browser_binding_hash ~ '^[0-9a-f]{64}$'),

    CONSTRAINT ck_auth_transactions_pkce_ciphertext
        CHECK (OCTET_LENGTH(pkce_verifier_ciphertext) > 0),

    CONSTRAINT ck_auth_transactions_expiry
        CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS idx_auth_transactions_expiry
    ON public.auth_transactions (expires_at);

-- Runtime can create, validate, consume and clean up transactions.
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.auth_transactions
TO coldchain_runtime;
