from app.db.connection import get_db_connection


def main():
    connection = None
    cursor = None

    try:
        print("Connecting to ColdChainDB...")

        connection = get_db_connection()
        cursor = connection.cursor()

        # Verify the SQL Server login identity.
        cursor.execute("SELECT SUSER_SNAME()")
        login = cursor.fetchone()[0]

        print("Connected successfully.")
        print(f"SQL Server login: {login}")

        # Verify access to the approved semantic view.
        cursor.execute(
            """
            SELECT COUNT_BIG(*)
            FROM agent_views.vw_telemetry_overview
            """
        )

        record_count = cursor.fetchone()[0]

        print(f"Telemetry records accessible: {record_count:,}")

        if login != "coldchain_agent_login":
            raise PermissionError(
                "Unexpected SQL Server login detected."
            )

        print("\nAGENT DATABASE CONNECTION: PASS")

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()

        print("Database connection closed.")


if __name__ == "__main__":
    main()