
from app.db.connection import get_db_connection


VIEWS = [
    "agent_views.vw_telemetry_overview",
    "agent_views.vw_tier2_escalation_candidates",
    "agent_views.vw_temperature_review_candidates",
]


def main():
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        for view in VIEWS:
            print(f"\n========== {view} ==========")

            cursor.execute(
                """
                SELECT
                    COLUMN_NAME,
                    DATA_TYPE,
                    ORDINAL_POSITION
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = 'agent_views'
                  AND TABLE_NAME = ?
                ORDER BY ORDINAL_POSITION
                """,
                view.split(".")[1],
            )

            columns = cursor.fetchall()

            for column in columns:
                print(
                    f"{column.ORDINAL_POSITION}. "
                    f"{column.COLUMN_NAME} "
                    f"({column.DATA_TYPE})"
                )

        cursor.close()

    finally:
        connection.close()
        print("\nDatabase connection closed.")


if __name__ == "__main__":
    main()
