
from datetime import datetime
from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row


async def create_auth_transaction(
    connection: AsyncConnection,
    *,
    state_hash: str,
    nonce_hash: str,
    browser_binding_hash: str,
    pkce_verifier_ciphertext: bytes,
    expires_at: datetime,
) -> None:
    """Persist a short-lived OAuth transaction."""

    await connection.execute(
        """
        INSERT INTO public.auth_transactions (
            state_hash,
            nonce_hash,
            browser_binding_hash,
            pkce_verifier_ciphertext,
            expires_at
        )
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            state_hash,
            nonce_hash,
            browser_binding_hash,
            pkce_verifier_ciphertext,
            expires_at,
        ),
    )


async def consume_auth_transaction(
    connection: AsyncConnection,
    *,
    state_hash: str,
    browser_binding_hash: str,
) -> dict[str, Any] | None:
    """Atomically consume a valid OAuth transaction."""

    async with connection.transaction():
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                SELECT
                    state_hash,
                    nonce_hash,
                    browser_binding_hash,
                    pkce_verifier_ciphertext,
                    expires_at,
                    consumed_at
                FROM public.auth_transactions
                WHERE state_hash = %s
                FOR UPDATE
                """,
                (state_hash,),
            )

            record = await cursor.fetchone()

            if record is None:
                return None

            if record["consumed_at"] is not None:
                return None

            if record["expires_at"] <= datetime.now().astimezone():
                return None

            if (
                record["browser_binding_hash"].strip()
                != browser_binding_hash
            ):
                return None

            await cursor.execute(
                """
                UPDATE public.auth_transactions
                SET consumed_at = CURRENT_TIMESTAMP
                WHERE state_hash = %s
                  AND consumed_at IS NULL
                """,
                (state_hash,),
            )

            return record


async def create_auth_session(
    connection: AsyncConnection,
    *,
    session_id_hash: str,
    issuer: str,
    subject: str,
    client_id: str,
    access_token_ciphertext: bytes,
    refresh_token_ciphertext: bytes,
    access_token_expires_at: datetime,
    refresh_token_expires_at: datetime,
) -> None:
    """Create an encrypted authentication session."""

    await connection.execute(
        """
        INSERT INTO public.auth_sessions (
            session_id_hash,
            issuer,
            subject,
            client_id,
            access_token_ciphertext,
            refresh_token_ciphertext,
            access_token_expires_at,
            refresh_token_expires_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            session_id_hash,
            issuer,
            subject,
            client_id,
            access_token_ciphertext,
            refresh_token_ciphertext,
            access_token_expires_at,
            refresh_token_expires_at,
        ),
    )


async def get_auth_session(
    connection: AsyncConnection,
    session_id_hash: str,
) -> dict[str, Any] | None:
    """Retrieve a non-revoked, non-expired authentication session."""

    async with connection.cursor(row_factory=dict_row) as cursor:
        await cursor.execute(
            """
            SELECT *
            FROM public.auth_sessions
            WHERE session_id_hash = %s
              AND revoked_at IS NULL
              AND refresh_token_expires_at > CURRENT_TIMESTAMP
            """,
            (session_id_hash,),
        )

        return await cursor.fetchone()


async def get_auth_session_for_update(
    connection: AsyncConnection,
    session_id_hash: str,
) -> dict[str, Any] | None:
    """Retrieve and lock a valid session for token refresh."""

    async with connection.cursor(row_factory=dict_row) as cursor:
        await cursor.execute(
            """
            SELECT *
            FROM public.auth_sessions
            WHERE session_id_hash = %s
              AND revoked_at IS NULL
              AND refresh_token_expires_at > CURRENT_TIMESTAMP
            FOR UPDATE
            """,
            (session_id_hash,),
        )

        return await cursor.fetchone()

async def update_auth_session_tokens(
    connection: AsyncConnection,
    *,
    session_id_hash: str,
    access_token_ciphertext: bytes,
    refresh_token_ciphertext: bytes,
    access_token_expires_at: datetime,
    refresh_token_expires_at: datetime,
) -> bool:
    """Atomically persist rotated encrypted tokens."""

    cursor = await connection.execute(
        """
        UPDATE public.auth_sessions
        SET
            access_token_ciphertext = %s,
            refresh_token_ciphertext = %s,
            access_token_expires_at = %s,
            refresh_token_expires_at = %s,
            updated_at = CURRENT_TIMESTAMP,
            last_seen_at = CURRENT_TIMESTAMP
        WHERE session_id_hash = %s
          AND revoked_at IS NULL
          AND refresh_token_expires_at > CURRENT_TIMESTAMP
        """,
        (
            access_token_ciphertext,
            refresh_token_ciphertext,
            access_token_expires_at,
            refresh_token_expires_at,
            session_id_hash,
        ),
    )

    return cursor.rowcount == 1


async def revoke_auth_session(
    connection: AsyncConnection,
    session_id_hash: str,
) -> bool:
    """Revoke an authentication session."""

    cursor = await connection.execute(
        """
        UPDATE public.auth_sessions
        SET
            revoked_at = CURRENT_TIMESTAMP,
            updated_at = CURRENT_TIMESTAMP
        WHERE session_id_hash = %s
          AND revoked_at IS NULL
        """,
        (session_id_hash,),
    )

    return cursor.rowcount == 1


async def delete_expired_auth_transactions(
    connection: AsyncConnection,
) -> int:
    """Delete expired OAuth transactions."""

    cursor = await connection.execute(
        """
        DELETE FROM public.auth_transactions
        WHERE expires_at <= CURRENT_TIMESTAMP
           OR consumed_at IS NOT NULL
        """
    )

    return cursor.rowcount
