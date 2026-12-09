
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.db.connection import get_db_connection


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1",
    tags=["Dashboard"],
)


def _serialize_value(value: Any) -> Any:
    """Convert SQL Server values into JSON-compatible values."""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    return value


@router.get("/dashboard")
def get_dashboard_metrics(
    current_user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Return authenticated full-dataset monitoring metrics."""

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Full-dataset aggregate metrics.
        cursor.execute(
            """
            SELECT
                COUNT_BIG(*) AS total_records,
                SUM(
                    CASE WHEN iot_temperature > 4
                    THEN 1 ELSE 0 END
                ) AS temperature_above_4c,
                SUM(
                    CASE WHEN iot_temperature < 0
                    THEN 1 ELSE 0 END
                ) AS temperature_below_0c,
                AVG(iot_temperature) AS average_temperature,
                AVG(delay_probability) AS average_delay_probability,
                MIN(recorded_at) AS first_record,
                MAX(recorded_at) AS latest_record
            FROM agent_views.vw_telemetry_overview
            """
        )

        summary_row = cursor.fetchone()

        if summary_row is None:
            raise RuntimeError(
                "Dashboard aggregate query returned no result."
            )

        summary = {
            "total_records": summary_row[0],
            "temperature_above_4c": summary_row[1],
            "temperature_below_0c": summary_row[2],
            "average_temperature": _serialize_value(summary_row[3]),
            "average_delay_probability": _serialize_value(summary_row[4]),
            "first_record": _serialize_value(summary_row[5]),
            "latest_record": _serialize_value(summary_row[6]),
        }

        # Full-dataset risk distribution.
        cursor.execute(
            """
            SELECT
                risk_classification,
                COUNT_BIG(*) AS record_count
            FROM agent_views.vw_telemetry_overview
            GROUP BY risk_classification
            ORDER BY risk_classification
            """
        )

        risk_distribution = [
            {
                "risk_classification": row[0],
                "record_count": row[1],
            }
            for row in cursor.fetchall()
        ]

        # Recent records are intentionally limited to 20.
        cursor.execute(
            """
            SELECT TOP (20)
                telemetry_id,
                recorded_at,
                latitude,
                longitude,
                iot_temperature,
                risk_classification,
                delay_probability,
                eta_variation_hours,
                traffic_congestion_level,
                port_congestion_level,
                disruption_likelihood_score
            FROM agent_views.vw_telemetry_overview
            ORDER BY recorded_at DESC, telemetry_id DESC
            """
        )

        column_names = [
            column[0] for column in cursor.description
        ]

        recent_records = [
            {
                column_names[index]: _serialize_value(value)
                for index, value in enumerate(row)
            }
            for row in cursor.fetchall()
        ]

        return {
            "summary": summary,
            "risk_distribution": risk_distribution,
            "recent_records": recent_records,
            "recent_records_limit": 20,
        }

    except Exception as exc:
        logger.exception("Dashboard metrics query failed.")

        raise HTTPException(
            status_code=503,
            detail="Dashboard metrics are temporarily unavailable.",
        ) from exc

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()
