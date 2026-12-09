
from uuid import UUID, uuid4

from psycopg import AsyncConnection
from psycopg.rows import dict_row


class ConversationNotFoundError(Exception):
    """Raised when a conversation is not owned by the authenticated user."""


async def create_conversation(
    connection: AsyncConnection,
    issuer: str,
    subject: str,
) -> tuple[str, UUID]:
    """Create a public conversation ID and its private LangGraph thread ID."""

    conversation_id = f"coldchain-{uuid4().hex}"
    thread_id = uuid4()

    await connection.execute(
        """
        INSERT INTO public.conversation_ownership (
            issuer,
            subject,
            conversation_id,
            thread_id
        )
        VALUES (%s, %s, %s, %s)
        """,
        (issuer, subject, conversation_id, thread_id),
    )

    return conversation_id, thread_id


async def get_owned_conversation(
    connection: AsyncConnection,
    issuer: str,
    subject: str,
    conversation_id: str,
) -> UUID:
    """Return the internal thread ID only for its authenticated owner."""

    async with connection.cursor(row_factory=dict_row) as cursor:
        await cursor.execute(
            """
            SELECT thread_id
            FROM public.conversation_ownership
            WHERE issuer = %s
              AND subject = %s
              AND conversation_id = %s
            """,
            (issuer, subject, conversation_id),
        )

        record = await cursor.fetchone()

    if record is None:
        raise ConversationNotFoundError

    return record["thread_id"]