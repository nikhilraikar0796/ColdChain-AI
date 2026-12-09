
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from app.api.repositories.auth import (
    consume_auth_transaction,
    create_auth_session,
    create_auth_transaction,
    delete_expired_auth_transactions,
    get_auth_session,
    get_auth_session_for_update,
    revoke_auth_session,
    update_auth_session_tokens,
)


class FakeConnection:
    def __init__(self, record=None, rowcount=1):
        self.record = record
        self.rowcount = rowcount
        self.executed_queries = []
        self.executed_params = []
        self.transaction_count = 0

    @asynccontextmanager
    async def transaction(self):
        self.transaction_count += 1
        yield

    async def execute(self, query, params=None, **kwargs):
        self.executed_queries.append(query)
        self.executed_params.append(params)

        if query.lstrip().upper().startswith("SELECT"):
            return FakeCursor(self.record)

        return FakeCursor(rowcount=self.rowcount)

    def cursor(self, row_factory=None):
        return FakeCursor(
            record=self.record,
            rowcount=self.rowcount,
            connection=self,
            row_factory=row_factory,
        )


class FakeCursor:
    def __init__(
        self,
        record=None,
        rowcount=1,
        connection=None,
        row_factory=None,
    ):
        self.record = record
        self.rowcount = rowcount
        self.connection = connection
        self.row_factory = row_factory

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def execute(self, query, params=None):
        if self.connection is not None:
            self.connection.executed_queries.append(query)
            self.connection.executed_params.append(params)

        return self

    async def fetchone(self):
        return self.record


def test_create_auth_transaction():
    connection = FakeConnection()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    asyncio.run(
        create_auth_transaction(
            connection,
            state_hash="a" * 64,
            nonce_hash="b" * 64,
            browser_binding_hash="c" * 64,
            pkce_verifier_ciphertext=b"encrypted-verifier",
            expires_at=expires_at,
        )
    )

    assert "INSERT INTO public.auth_transactions" in (
        connection.executed_queries[0]
    )
    assert connection.executed_params[0][0] == "a" * 64


def test_consume_auth_transaction_success():
    record = {
        "state_hash": "a" * 64,
        "nonce_hash": "b" * 64,
        "browser_binding_hash": "c" * 64,
        "pkce_verifier_ciphertext": b"encrypted-verifier",
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=5),
        "consumed_at": None,
    }

    connection = FakeConnection(record=record)

    result = asyncio.run(
        consume_auth_transaction(
            connection,
            state_hash="a" * 64,
            browser_binding_hash="c" * 64,
        )
    )

    assert result == record
    assert connection.transaction_count == 1
    assert "FOR UPDATE" in connection.executed_queries[0]
    assert "SET consumed_at = CURRENT_TIMESTAMP" in (
        connection.executed_queries[1]
    )


def test_consume_auth_transaction_rejects_replay():
    record = {
        "state_hash": "a" * 64,
        "nonce_hash": "b" * 64,
        "browser_binding_hash": "c" * 64,
        "pkce_verifier_ciphertext": b"encrypted-verifier",
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=5),
        "consumed_at": datetime.now(timezone.utc),
    }

    connection = FakeConnection(record=record)

    result = asyncio.run(
        consume_auth_transaction(
            connection,
            state_hash="a" * 64,
            browser_binding_hash="c" * 64,
        )
    )

    assert result is None
    assert connection.transaction_count == 1
    assert len(connection.executed_queries) == 1


def test_consume_auth_transaction_rejects_wrong_browser_binding():
    record = {
        "state_hash": "a" * 64,
        "nonce_hash": "b" * 64,
        "browser_binding_hash": "c" * 64,
        "pkce_verifier_ciphertext": b"encrypted-verifier",
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=5),
        "consumed_at": None,
    }

    connection = FakeConnection(record=record)

    result = asyncio.run(
        consume_auth_transaction(
            connection,
            state_hash="a" * 64,
            browser_binding_hash="d" * 64,
        )
    )

    assert result is None
    assert len(connection.executed_queries) == 1


def test_consume_auth_transaction_rejects_expired_transaction():
    record = {
        "state_hash": "a" * 64,
        "nonce_hash": "b" * 64,
        "browser_binding_hash": "c" * 64,
        "pkce_verifier_ciphertext": b"encrypted-verifier",
        "expires_at": datetime.now(timezone.utc) - timedelta(minutes=1),
        "consumed_at": None,
    }

    connection = FakeConnection(record=record)

    result = asyncio.run(
        consume_auth_transaction(
            connection,
            state_hash="a" * 64,
            browser_binding_hash="c" * 64,
        )
    )

    assert result is None
    assert len(connection.executed_queries) == 1


def test_create_auth_session():
    connection = FakeConnection()

    asyncio.run(
        create_auth_session(
            connection,
            session_id_hash="a" * 64,
            issuer="test-issuer",
            subject="test-subject",
            client_id="coldchain-frontend",
            access_token_ciphertext=b"encrypted-access",
            refresh_token_ciphertext=b"encrypted-refresh",
            access_token_expires_at=datetime.now(timezone.utc),
            refresh_token_expires_at=(
                datetime.now(timezone.utc) + timedelta(hours=1)
            ),
        )
    )

    assert "INSERT INTO public.auth_sessions" in (
        connection.executed_queries[0]
    )
    assert connection.executed_params[0][0] == "a" * 64


def test_get_auth_session_returns_record():
    record = {"session_id_hash": "a" * 64}
    connection = FakeConnection(record=record)

    result = asyncio.run(
        get_auth_session(connection, "a" * 64)
    )

    assert result == record
    assert "revoked_at IS NULL" in connection.executed_queries[0]


def test_get_auth_session_for_update_uses_row_lock():
    record = {"session_id_hash": "a" * 64}
    connection = FakeConnection(record=record)

    result = asyncio.run(
        get_auth_session_for_update(connection, "a" * 64)
    )

    assert result == record
    assert "FOR UPDATE" in connection.executed_queries[0]


def test_update_auth_session_tokens():
    connection = FakeConnection(rowcount=1)

    result = asyncio.run(
        update_auth_session_tokens(
            connection,
            session_id_hash="a" * 64,
            access_token_ciphertext=b"new-access",
            refresh_token_ciphertext=b"new-refresh",
            access_token_expires_at=datetime.now(timezone.utc),
            refresh_token_expires_at=(
                datetime.now(timezone.utc) + timedelta(hours=1)
            ),
        )
    )

    assert result is True
    assert "UPDATE public.auth_sessions" in (
        connection.executed_queries[0]
    )
    assert "revoked_at IS NULL" in connection.executed_queries[0]


def test_update_auth_session_tokens_rejects_missing_session():
    connection = FakeConnection(rowcount=0)

    result = asyncio.run(
        update_auth_session_tokens(
            connection,
            session_id_hash="a" * 64,
            access_token_ciphertext=b"new-access",
            refresh_token_ciphertext=b"new-refresh",
            access_token_expires_at=datetime.now(timezone.utc),
            refresh_token_expires_at=(
                datetime.now(timezone.utc) + timedelta(hours=1)
            ),
        )
    )

    assert result is False


def test_revoke_auth_session():
    connection = FakeConnection(rowcount=1)

    result = asyncio.run(
        revoke_auth_session(connection, "a" * 64)
    )

    assert result is True
    assert "revoked_at = CURRENT_TIMESTAMP" in (
        connection.executed_queries[0]
    )


def test_delete_expired_auth_transactions():
    connection = FakeConnection(rowcount=3)

    result = asyncio.run(
        delete_expired_auth_transactions(connection)
    )

    assert result == 3
    assert "DELETE FROM public.auth_transactions" in (
        connection.executed_queries[0]
    )
