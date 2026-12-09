-- Migration 001: Create authenticated conversation ownership.
-- Keeps application ownership records separate from LangGraph checkpoints.

CREATE TABLE IF NOT EXISTS public.conversation_ownership (
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    conversation_id VARCHAR(128) NOT NULL,
    thread_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_conversation_ownership
        PRIMARY KEY (issuer, subject, conversation_id),

    CONSTRAINT uq_conversation_ownership_thread
        UNIQUE (thread_id),

    CONSTRAINT ck_conversation_ownership_issuer
        CHECK (LENGTH(BTRIM(issuer)) > 0),

    CONSTRAINT ck_conversation_ownership_subject
        CHECK (LENGTH(BTRIM(subject)) > 0),

    CONSTRAINT ck_conversation_ownership_id
        CHECK (LENGTH(BTRIM(conversation_id)) > 0)
);

-- Runtime can create and retrieve ownership mappings.
-- No UPDATE or DELETE permissions are granted.
GRANT SELECT, INSERT
ON TABLE public.conversation_ownership
TO coldchain_runtime;