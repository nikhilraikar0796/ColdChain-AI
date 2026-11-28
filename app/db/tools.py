
import logging
import time

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from langchain_core.tools import tool

from app.db.connection import get_db_connection


logger = logging.getLogger(__name__)

MAX_RESULT_LIMIT = 500


def _serialize_value(value: Any) -> Any:
    """Convert SQL Server values into JSON-friendly Python values."""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    return value


def _fetch_view_records(
    query: str,
    limit: int,
) -> list[dict[str, Any]]:
    """Execute a controlled SELECT query against an approved view."""

    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("Result limit must be an integer.")

    if not 1 <= limit <= MAX_RESULT_LIMIT:
        raise ValueError(
            f"Result limit must be between 1 and {MAX_RESULT_LIMIT}."
        )

    connection = None
    cursor = None
    start_time = time.perf_counter()

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(query, limit)

        column_names = [
            column[0] for column in cursor.description
        ]

        rows = cursor.fetchall()

        records = [
            {
                column_names[index]: _serialize_value(value)
                for index, value in enumerate(row)
            }
            for row in rows
        ]

        logger.info(
            "SQL view retrieval completed",
            extra={
                "record_count": len(records),
                "requested_limit": limit,
                "duration_ms": round(
                    (time.perf_counter() - start_time) * 1000,
                    2,
                ),
            },
        )

        return records

    except Exception:
        logger.exception(
            "SQL view retrieval failed",
            extra={
                "requested_limit": limit,
                "duration_ms": round(
                    (time.perf_counter() - start_time) * 1000,
                    2,
                ),
            },
        )
        raise

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


@tool
def get_telemetry_overview(limit: int = 20) -> list[dict[str, Any]]:
    """Retrieve the latest operational telemetry records.

    Use this tool for general questions about cold-chain logistics
    telemetry, shipment conditions, locations, and operational metrics.
    """

    query = """
        SELECT TOP (?)
            telemetry_id,
            recorded_at,
            latitude,
            longitude,
            iot_temperature,
            risk_classification,
            delay_probability,
            eta_variation_hours,
            disruption_likelihood_score,
            traffic_congestion_level,
            port_congestion_level,
            fuel_consumption_rate,
            delivery_time_deviation
        FROM agent_views.vw_telemetry_overview
        ORDER BY recorded_at DESC, telemetry_id DESC
    """

    return _fetch_view_records(query, limit)


@tool
def get_tier2_escalation_candidates(
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Retrieve records identified as Tier 2 escalation candidates.

    Use this tool to investigate high-risk records and their
    escalation conditions. The view reflects the deterministic
    rule-engine criteria, not a confirmed real-world incident.
    """

    query = """
        SELECT TOP (?)
            telemetry_id,
            recorded_at,
            latitude,
            longitude,
            risk_classification,
            delay_probability,
            eta_variation_hours,
            disruption_likelihood_score,
            tier2_escalation_condition_met,
            escalation_status_note
        FROM agent_views.vw_tier2_escalation_candidates
        ORDER BY recorded_at DESC, telemetry_id DESC
    """

    return _fetch_view_records(query, limit)


@tool
def get_temperature_review_candidates(
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Retrieve records requiring temperature-related review.

    Use this tool to investigate temperature readings above 4°C.
    Check applicability_note before treating a record as a confirmed
    fresh-perishable cargo temperature breach.
    """

    query = """
        SELECT TOP (?)
            telemetry_id,
            recorded_at,
            latitude,
            longitude,
            iot_temperature,
            eta_variation_hours,
            risk_classification,
            delay_probability,
            temperature_above_4c,
            applicability_note
        FROM agent_views.vw_temperature_review_candidates
        ORDER BY recorded_at DESC, telemetry_id DESC
    """

    return _fetch_view_records(query, limit)


COLD_CHAIN_TOOLS = [
    get_telemetry_overview,
    get_tier2_escalation_candidates,
    get_temperature_review_candidates,
]
