
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from langchain_core.tools import tool

from app.db.connection import get_db_connection
from app.rules.engine import ColdChainRuleEngine


def _serialize_value(value: Any) -> Any:
    """Convert database values into JSON-friendly Python values."""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    return value


def _serialize_rule_result(result: Any) -> dict[str, Any]:
    """Convert a RuleResult into a structured dictionary."""

    return {
        "rule_id": result.rule_id,
        "rule_name": result.rule_name,
        "status": result.status.value,
        "severity": (
            result.severity.value
            if result.severity is not None
            else None
        ),
        "message": result.message,
        "recommended_action": result.recommended_action,
        "record_id": result.record_id,
        "evidence": result.evidence,
        "limitations": result.limitations,
    }



@tool
def evaluate_cold_chain_rules(telemetry_id: int) -> dict[str, Any]:
    """
    Evaluate all deterministic ColdChain-AI SOP rules for a telemetry record.

    Provide the telemetry_id of an existing record. The tool retrieves
    the record from the approved read-only semantic view and evaluates
    CC-001, CC-002 and CC-003 using the deterministic rule engine.

    Missing business attributes must remain NOT_EVALUABLE.
    """

    if isinstance(telemetry_id, bool) or not isinstance(telemetry_id, int):
        return {
            "status": "error",
            "message": "telemetry_id must be an integer.",
        }

    if telemetry_id <= 0:
        return {
            "status": "error",
            "message": "telemetry_id must be a positive integer.",
        }

    query = """
        SELECT TOP (1) *
        FROM agent_views.vw_telemetry_overview
        WHERE telemetry_id = ?
    """

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(query, telemetry_id)
        row = cursor.fetchone()

        if row is None:
            return {
                "status": "not_found",
                "telemetry_id": telemetry_id,
                "message": (
                    f"No telemetry record found for ID {telemetry_id}."
                ),
            }

        columns = [
            column[0]
            for column in cursor.description
        ]

        record = {
            column: _serialize_value(value)
            for column, value in zip(columns, row)
        }

        rule_engine = ColdChainRuleEngine()
        rule_results = rule_engine.evaluate_all(record)

        serialized_results = [
            _serialize_rule_result(result)
            for result in rule_results
        ]

        triggered_count = sum(
            result["status"] == "triggered"
            for result in serialized_results
        )

        not_triggered_count = sum(
            result["status"] == "not_triggered"
            for result in serialized_results
        )

        not_evaluable_count = sum(
            result["status"] == "not_evaluable"
            for result in serialized_results
        )

        return {
            "status": "success",
            "telemetry_id": telemetry_id,
            "record_source": "agent_views.vw_telemetry_overview",
            "summary": {
                "total_rules": len(serialized_results),
                "triggered_count": triggered_count,
                "not_triggered_count": not_triggered_count,
                "not_evaluable_count": not_evaluable_count,
            },
            "rule_results": serialized_results,
        }

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


RULE_TOOLS = [
    evaluate_cold_chain_rules,
]
