import pyodbc

from app.core.config import get_settings


EXPECTED_AGENT_LOGIN = "coldchain_agent_login"


def get_db_connection() -> pyodbc.Connection:
    """Create a SQL Server connection using the restricted agent account."""

    settings = get_settings()

    # Prevent accidental use of an administrator account.
    if settings.db_user != EXPECTED_AGENT_LOGIN:
        raise PermissionError(
            "Database connection must use the restricted "
            "coldchain_agent_login account."
        )

    if not settings.db_password.get_secret_value():
        raise ValueError("Database password is not configured.")

    connection = pyodbc.connect(
        settings.database_connection_string,
        timeout=15,
    )

    return connection
