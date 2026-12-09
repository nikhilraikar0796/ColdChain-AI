
import hashlib
import re
from pathlib import Path

import psycopg
from psycopg import sql

from app.core.config import get_postgres_migration_settings


MIGRATIONS_DIR = Path(__file__).parent / "migrations"

SCHEMA_OWNER = "coldchain_schema_owner"

MIGRATION_PATTERN = re.compile(
    r"^(?P<version>\d{3})_[a-z0-9_]+\.sql$"
)

# Dedicated application migration lock.
ADVISORY_LOCK_KEY = 734821650129


def discover_migrations() -> list[tuple[str, str, str, str]]:
    """Validate migration filenames and calculate SHA-256 checksums."""

    if not MIGRATIONS_DIR.is_dir():
        raise FileNotFoundError(
            f"Migration directory not found: {MIGRATIONS_DIR}"
        )

    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

    migrations = []
    discovered_versions = set()

    for migration_file in migration_files:
        match = MIGRATION_PATTERN.fullmatch(
            migration_file.name
        )

        if match is None:
            raise ValueError(
                f"Invalid migration filename: {migration_file.name}"
            )

        version = match.group("version")

        if version in discovered_versions:
            raise ValueError(
                f"Duplicate migration version: {version}"
            )

        discovered_versions.add(version)

        migration_bytes = migration_file.read_bytes()

        try:
            migration_sql = migration_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(
                f"Migration is not valid UTF-8: {migration_file.name}"
            ) from None

        if not migration_sql.strip():
            raise ValueError(
                f"Migration file is empty: {migration_file.name}"
            )

        checksum = hashlib.sha256(
            migration_bytes
        ).hexdigest()

        migrations.append(
            (version, migration_file.name, migration_sql, checksum)
        )

    return migrations


def create_migration_table(
    connection: psycopg.Connection,
) -> None:
    """Create application migration metadata under the schema owner."""

    with connection.transaction():
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS public.schema_migrations (
                version VARCHAR(20) PRIMARY KEY,
                filename TEXT NOT NULL UNIQUE,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def apply_migration(
    connection: psycopg.Connection,
    version: str,
    filename: str,
    migration_sql: str,
    checksum: str,
) -> None:
    """Apply one migration atomically and record its checksum."""

    with connection.transaction():

        existing = connection.execute(
            """
            SELECT filename, checksum
            FROM public.schema_migrations
            WHERE version = %s
            """,
            (version,),
        ).fetchone()

        if existing:
            existing_filename, existing_checksum = existing

            if existing_filename != filename:
                raise RuntimeError(
                    f"Migration filename conflict for version {version}."
                )

            if existing_checksum.strip() != checksum:
                raise RuntimeError(
                    f"Checksum mismatch for applied migration: {filename}. "
                    "Applied migrations must not be modified."
                )

            print(f"Already applied and verified: {filename}")
            return

        print(f"Applying: {filename}")

        connection.execute(migration_sql)

        connection.execute(
            """
            INSERT INTO public.schema_migrations (
                version,
                filename,
                checksum
            )
            VALUES (%s, %s, %s)
            """,
            (version, filename, checksum),
        )

    print(f"Applied successfully: {filename}")


def main() -> None:
    migrations = discover_migrations()

    if not migrations:
        print("No migration files found.")
        return

    settings = get_postgres_migration_settings()

    if not settings.password.get_secret_value():
        raise RuntimeError(
            "Migration database password is not configured. "
            "Check the local .env.migrations file."
        )

    print("Connecting using the dedicated migration account...")

    with psycopg.connect(
        settings.connection_string,
        autocommit=True,
    ) as connection:

        try:
            # Explicitly assume the non-login schema-owner role.
            connection.execute(
                sql.SQL("SET ROLE {}").format(
                    sql.Identifier(SCHEMA_OWNER)
                )
            )

            # Prevent concurrent application migration processes.
            connection.execute(
                "SELECT pg_advisory_lock(%s)",
                (ADVISORY_LOCK_KEY,),
            )

            print("Migration advisory lock acquired.")

            create_migration_table(connection)

            for version, filename, migration_sql, checksum in migrations:
                apply_migration(
                    connection,
                    version,
                    filename,
                    migration_sql,
                    checksum,
                )

            print("Application database migrations completed.")

        finally:
            # Session-level lock is explicitly released.
            connection.execute(
                "SELECT pg_advisory_unlock(%s)",
                (ADVISORY_LOCK_KEY,),
            )

            print("Migration advisory lock released.")


if __name__ == "__main__":
    main()
