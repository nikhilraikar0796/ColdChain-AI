
from langchain_core.messages import ToolMessage

from app.agents.nodes import _collect_evidence
import json

def make_tool_message(name, content, status="success"):
    return ToolMessage(
        content=json.dumps(content),
        name=name,
        tool_call_id="test-call-001",
        status=status,
    )



def test_valid_sql_telemetry_record_is_collected():
    message = make_tool_message(
        "get_telemetry_overview",
        {
            "telemetry_id": 6,
            "risk_classification": "High Risk",
            "iot_temperature": 11.3,
        },
    )

    evidence = _collect_evidence([message])

    assert len(evidence["sql_results"]) == 1
    assert evidence["sql_results"][0]["telemetry_id"] == 6


def test_sql_error_payload_is_not_collected_as_evidence():
    message = make_tool_message(
        "get_telemetry_overview",
        {
            "error": "Database connection failed",
            "message": "Unable to retrieve telemetry",
        },
    )

    evidence = _collect_evidence([message])

    assert evidence["sql_results"] == []
    assert evidence["sources"] == []


def test_sql_unknown_payload_is_not_collected_as_evidence():
    message = make_tool_message(
        "get_telemetry_overview",
        {
            "message": "Temporary service interruption",
            "details": "Please retry",
        },
    )

    evidence = _collect_evidence([message])

    assert evidence["sql_results"] == []


def test_explicit_tool_error_status_is_rejected():
    message = make_tool_message(
        "get_telemetry_overview",
        {
            "telemetry_id": 6,
            "risk_classification": "High Risk",
        },
        status="error",
    )

    evidence = _collect_evidence([message])

    assert evidence["sql_results"] == []
    assert evidence["sources"] == []


def test_failed_rule_evaluation_is_not_collected():
    message = make_tool_message(
        "evaluate_cold_chain_rules",
        {
            "status": "error",
            "message": "Rule evaluation failed",
            "rule_results": [
                {"rule_id": "CC-001", "status": "triggered"}
            ],
        },
    )

    evidence = _collect_evidence([message])

    assert evidence["rule_results"] == []
    assert evidence["sources"] == []


def test_successful_rule_evaluation_is_collected():
    message = make_tool_message(
        "evaluate_cold_chain_rules",
        {
            "status": "success",
            "telemetry_id": 6,
            "rule_results": [
                {"rule_id": "CC-001", "status": "triggered"}
            ],
        },
    )

    evidence = _collect_evidence([message])

    assert len(evidence["rule_results"]) == 1
    assert evidence["rule_results"][0]["telemetry_id"] == 6


def test_failed_sop_result_is_not_collected():
    message = make_tool_message(
        "search_cold_chain_sop",
        {
            "status": "failed",
            "content": "This is not verified SOP evidence.",
            "source": "Unknown",
        },
    )

    evidence = _collect_evidence([message])

    assert evidence["sop_results"] == []
    assert evidence["sop_context"] == []


def test_successful_sop_result_is_collected():
    message = make_tool_message(
        "search_cold_chain_sop",
        {
            "content": "Verified SOP section content.",
            "source": "Cold Chain SOP",
            "version": "2.4",
            "section_number": "1",
            "section_title": "Temperature Control",
        },
    )

    evidence = _collect_evidence([message])

    assert len(evidence["sop_results"]) == 1
    assert evidence["sop_context"] == [
        "Verified SOP section content."
    ]
