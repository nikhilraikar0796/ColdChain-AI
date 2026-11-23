
import getpass
import hmac

import pyodbc

from app.core.config import get_settings


def main():
    settings = get_settings()

    print("Enter the restricted AI agent login password.")
    entered_password = getpass.getpass("AI agent login password: ")

    configured_password = settings.db_password.get_secret_value()

    passwords_match = hmac.compare_digest(
        entered_password,
        configured_password,
    )

    print("\n========== PASSWORD COMPARISON ==========")
    print(f"Password loaded from .env: {bool(configured_password)}")
    print(f"Interactive and .env passwords match: {passwords_match}")

    escaped_password = entered_password.replace("}", "}}")

    connection_string = (
        f"DRIVER={{{settings.db_driver}}};"
        f"SERVER=tcp:{settings.db_host},{settings.db_port};"
        f"DATABASE={settings.db_name};"
        f"UID={settings.db_user};"
        f"PWD={{{escaped_password}}};"
        "Encrypt=yes;"
        f"TrustServerCertificate="
        f"{'yes' if settings.db_trust_server_certificate else 'no'};"
        "Connection Timeout=15;"
    )

    connection = None

    try:
        print("\n========== CONNECTION TEST ==========")

        connection = pyodbc.connect(
            connection_string,
            timeout=15,
        )

        cursor = connection.cursor()

        cursor.execute("SELECT SUSER_SNAME()")
        login = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT_BIG(*) "
            "FROM agent_views.vw_telemetry_overview"
        )
        record_count = cursor.fetchone()[0]

        print("Connection successful.")
        print(f"SQL Server login: {login}")
        print(f"Accessible telemetry records: {record_count:,}")
        print("\nDIAGNOSTIC CONNECTION: PASS")

        cursor.close()

    finally:
        if connection is not None:
            connection.close()
            print("Database connection closed.")


if __name__ == "__main__":
    main()
