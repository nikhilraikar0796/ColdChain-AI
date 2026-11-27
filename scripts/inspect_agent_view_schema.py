
from app.db.connection import get_db_connection


VIEWS = [
    "vw_telemetry_overview",
    "vw_tier2_escalation_candidates",
    "vw_temperature_review_candidates",
]


def main():
    print("\nConnecting with the restricted application database account...")

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        print("\n========== AGENT VIEW SCHEMA ==========")

        for view_name in VIEWS:
            query = f"SELECT TOP (0) * FROM agent_views.[{view_name}]"
            cursor.execute(query)

            columns = [
                column[0]
                for column in cursor.description
            ]

            print(f"\nView: agent_views.{view_name}")
            print("-" * 45)

            for column in columns:
                print(f"- {column}")

        cursor.close()

        print("\nSchema inspection completed successfully.")

    finally:
        connection.close()
        print("Database connection closed.")


if __name__ == "__main__":
    main()
