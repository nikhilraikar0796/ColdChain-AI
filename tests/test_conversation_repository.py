
import asyncio
from uuid import UUID, uuid4

import pytest

from app.api.repositories.conversations import (
    ConversationNotFoundError,
    create_conversation,
    get_owned_conversation,
)


class FakeCursor:
    def __init__(self, record, connection=None):
        self.record = record
        self.connection = connection

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, query, params):
        if self.connection is not None:
            self.connection.executed_query = query
            self.connection.executed_params = params

    async def fetchone(self):
        return self.record


class FakeConnection:
    def __init__(self, record=None):
        self.record = record
        self.executed_query = None
        self.executed_params = None
        self.cursor_row_factory = None

    def cursor(self, *, row_factory=None):
        self.cursor_row_factory = row_factory
        return FakeCursor(self.record, self)

    async def execute(self, query, params):
        self.executed_query = query
        self.executed_params = params
        return FakeCursor(None)


def test_create_conversation_generates_separate_identifiers():
    connection = FakeConnection()

    conversation_id, thread_id = asyncio.run(
        create_conversation(
            connection,
            "test-issuer",
            "user-a",
        )
    )

    assert conversation_id.startswith("coldchain-")
    assert isinstance(thread_id, UUID)
    assert conversation_id != str(thread_id)

    assert "INSERT INTO public.conversation_ownership" in (
        connection.executed_query
    )

    assert connection.executed_params == (
        "test-issuer",
        "user-a",
        conversation_id,
        thread_id,
    )


def test_get_owned_conversation_returns_internal_thread_id():
    expected_thread_id = uuid4()

    connection = FakeConnection(
        record={"thread_id": expected_thread_id}
    )

    result = asyncio.run(
        get_owned_conversation(
            connection,
            "test-issuer",
            "user-a",
            "coldchain-existing",
        )
    )

    assert result == expected_thread_id

    assert connection.executed_params == (
        "test-issuer",
        "user-a",
        "coldchain-existing",
    )

    assert "issuer = %s" in connection.executed_query
    assert "subject = %s" in connection.executed_query
    assert "conversation_id = %s" in connection.executed_query

    from psycopg.rows import dict_row
    assert connection.cursor_row_factory is dict_row


def test_get_owned_conversation_rejects_unknown_or_other_user():
    connection = FakeConnection(record=None)

    with pytest.raises(ConversationNotFoundError):
        asyncio.run(
            get_owned_conversation(
                connection,
                "test-issuer",
                "user-b",
                "coldchain-user-a-conversation",
            )
        )
