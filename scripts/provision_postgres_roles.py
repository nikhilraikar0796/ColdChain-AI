
from pathlib import Path
import secrets

import psycopg
from psycopg import sql

from app.core.config import get_settings


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RUNTIME_ENV_FILE = PROJECT_ROOT / ".env.runtime"
MIGRATION_ENV_FILE = PROJECT_ROOT / ".env.migrations"

SCHEMA_OWNER = "coldchain_schema_owner"
MIGRATOR = "coldchain_migrator"
RUNTIME = "coldchain_runtime"

ALL_CHECKPOINT_TABLES = (
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
    "checkpoint_migrations",
)

RUNTIME_CHECKPOINT_TABLES = (
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
)

EXPECTED_ROLES = (
    SCHEMA_OWNER,
    MIGRATOR,
    RUNTIME,
)


def create_login_role(
    connection: psycopg.Connection,
    role_name: str,
    password: str,
) -> None:
    """Create a restricted login role."""

    connection.execute(
        sql.SQL(
            """
            CREATE ROLE {} LOGIN
                NOSUPERUSER
                NOCREATEDB
                NOCREATEROLE
                NOINHERIT
                PASSWORD {}
            """
        ).format(
            sql.Identifier(role_name),
            sql.Literal(password),
        )
    )


def environment_file_content(values: dict[str, str]) -> str:
    """Build environment-file content."""

    return "".join(
        f"{key}={value}\n"
        for key, value in values.items()
    )



def stage_credential_files(
    runtime_values: dict[str, str],
    migration_values: dict[str, str],
) -> tuple[Path, Path]:
    """Write both credential files to temporary paths."""

    staged_files = (
        (
            RUNTIME_ENV_FILE.with_suffix(
                RUNTIME_ENV_FILE.suffix + ".tmp"
            ),
            runtime_values,
        ),
        (
            MIGRATION_ENV_FILE.with_suffix(
                MIGRATION_ENV_FILE.suffix + ".tmp"
            ),
            migration_values,
        ),
    )

    try:
        for path, values in staged_files:
            path.write_text(
                environment_file_content(values),
                encoding="utf-8",
            )

    except Exception:
        for path, _ in staged_files:
            if path.exists():
                path.unlink()
        raise

    return staged_files[0][0], staged_files[1][0]



def cleanup_staged_credentials() -> None:
    """Remove temporary credential files after failed provisioning."""

    temporary_paths = (
        RUNTIME_ENV_FILE.with_suffix(
            RUNTIME_ENV_FILE.suffix + ".tmp"
        ),
        MIGRATION_ENV_FILE.with_suffix(
            MIGRATION_ENV_FILE.suffix + ".tmp"
        ),
    )

    for path in temporary_paths:
        if path.exists():
            path.unlink()


def provision_database_roles(
    settings,
    runtime_password: str,
    migration_password: str,
) -> None:
    """Create roles and assign restricted database permissions."""

    with psycopg.connect(
        settings.checkpoint_database_connection_string
    ) as connection:

        existing_roles = connection.execute(
            """
            SELECT rolname
            FROM pg_roles
            WHERE rolname = ANY(%s)
            """,
            (list(EXPECTED_ROLES),),
        ).fetchall()

        if existing_roles:
            existing_names = ", ".join(
                sorted(row[0] for row in existing_roles)
            )
            raise RuntimeError(
                "One or more proposed application roles already exist: "
                + existing_names
                + ". Inspect them before provisioning."
            )

        existing_tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                """
            ).fetchall()
        }

        missing_tables = (
            set(ALL_CHECKPOINT_TABLES) - existing_tables
        )

        if missing_tables:
            raise RuntimeError(
                "Expected LangGraph checkpoint tables are missing: "
                + ", ".join(sorted(missing_tables))
            )

        database_name = settings.checkpoint_db_name

        connection.execute(
            sql.SQL(
                """
                CREATE ROLE {} NOLOGIN
                    NOSUPERUSER
                    NOCREATEDB
                    NOCREATEROLE
                """
            ).format(sql.Identifier(SCHEMA_OWNER))
        )

        create_login_role(
            connection,
            MIGRATOR,
            migration_password,
        )

        create_login_role(
            connection,
            RUNTIME,
            runtime_password,
        )

        connection.execute(
            sql.SQL(
                "GRANT CONNECT ON DATABASE {} TO {}, {}"
            ).format(
                sql.Identifier(database_name),
                sql.Identifier(MIGRATOR),
                sql.Identifier(RUNTIME),
            )
        )

        connection.execute(
            sql.SQL(
                "GRANT USAGE, CREATE ON SCHEMA public TO {}"
            ).format(sql.Identifier(SCHEMA_OWNER))
        )

        connection.execute(
            sql.SQL(
                "GRANT {} TO {}"
            ).format(
                sql.Identifier(SCHEMA_OWNER),
                sql.Identifier(MIGRATOR),
            )
        )

        connection.execute(
            sql.SQL(
                "GRANT USAGE ON SCHEMA public TO {}"
            ).format(sql.Identifier(RUNTIME))
        )

        # Transfer ownership of all LangGraph checkpoint tables.
        for table_name in ALL_CHECKPOINT_TABLES:
            connection.execute(
                sql.SQL(
                    "ALTER TABLE public.{} OWNER TO {}"
                ).format(
                    sql.Identifier(table_name),
                    sql.Identifier(SCHEMA_OWNER),
                )
            )

        # Runtime gets access only to operational checkpoint tables.
        runtime_table_identifiers = [
            sql.Identifier("public", table_name)
            for table_name in RUNTIME_CHECKPOINT_TABLES
        ]

        connection.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE ON TABLE {} TO {}"
            ).format(
                sql.SQL(", ").join(runtime_table_identifiers),
                sql.Identifier(RUNTIME),
            )
        )


def publish_credential_files(
    runtime_temporary_path: Path,
    migration_temporary_path: Path,
) -> None:
    """Publish staged credentials without deleting partial successes."""

    publications = (
        (runtime_temporary_path, RUNTIME_ENV_FILE),
        (migration_temporary_path, MIGRATION_ENV_FILE),
    )

    try:
        for temporary_path, final_path in publications:
            temporary_path.replace(final_path)

    except OSError as exc:
        print()
        print("WARNING: Database provisioning committed successfully,")
        print("but credential-file publication was incomplete.")
        print("Do not rerun the provisioning script.")
        print()
        print("Credential file recovery status:")

        for temporary_path, final_path in publications:
            print(
                f"  {final_path.name}: "
                f"{'available' if final_path.exists() else 'not published'}"
            )
            print(
                f"  {temporary_path.name}: "
                f"{'available for recovery' if temporary_path.exists() else 'not present'}"
            )

        raise RuntimeError(
            "Recover the existing credential files before continuing. "
            "Do not recreate the PostgreSQL roles."
        ) from exc


def main() -> None:
    credential_paths = (
        RUNTIME_ENV_FILE,
        MIGRATION_ENV_FILE,
    )

    temporary_paths = (
        RUNTIME_ENV_FILE.with_suffix(
            RUNTIME_ENV_FILE.suffix + ".tmp"
        ),
        MIGRATION_ENV_FILE.with_suffix(
            MIGRATION_ENV_FILE.suffix + ".tmp"
        ),
    )

    if any(
        path.exists()
        for path in credential_paths + temporary_paths
    ):
        raise FileExistsError(
            "A PostgreSQL credential or temporary credential file "
            "already exists. Refusing to overwrite it."
        )

    settings = get_settings()

    runtime_password = secrets.token_urlsafe(48)
    migration_password = secrets.token_urlsafe(48)

    runtime_values = {
        "CHECKPOINT_RUNTIME_HOST": "127.0.0.1",
        "CHECKPOINT_RUNTIME_PORT": str(settings.checkpoint_db_port),
        "CHECKPOINT_RUNTIME_DATABASE": settings.checkpoint_db_name,
        "CHECKPOINT_RUNTIME_USER": RUNTIME,
        "CHECKPOINT_RUNTIME_PASSWORD": runtime_password,
    }

    migration_values = {
        "CHECKPOINT_MIGRATION_HOST": "127.0.0.1",
        "CHECKPOINT_MIGRATION_PORT": str(settings.checkpoint_db_port),
        "CHECKPOINT_MIGRATION_DATABASE": settings.checkpoint_db_name,
        "CHECKPOINT_MIGRATION_USER": MIGRATOR,
        "CHECKPOINT_MIGRATION_PASSWORD": migration_password,
    }

    runtime_temporary_path, migration_temporary_path = (
        stage_credential_files(
            runtime_values,
            migration_values,
        )
    )

    try:
        provision_database_roles(
            settings,
            runtime_password,
            migration_password,
        )

    except Exception:
        cleanup_staged_credentials()
        raise

    # The database transaction has committed.
    # Never delete credentials if publication now encounters an error.
    publish_credential_files(
        runtime_temporary_path,
        migration_temporary_path,
    )

    print()
    print("PostgreSQL role provisioning completed.")
    print("Created: coldchain_schema_owner (NOLOGIN)")
    print("Created: coldchain_migrator (restricted login)")
    print("Created: coldchain_runtime (restricted login)")
    print("Transferred ownership of all four checkpoint tables.")
    print("Runtime access limited to three operational checkpoint tables.")
    print("Created both local credential files.")
    print("Passwords were generated locally and not displayed.")


if __name__ == "__main__":
    main()
