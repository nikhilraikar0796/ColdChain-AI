
import json

from langchain_core.messages import ToolMessage

from app.agents.nodes import _collect_evidence


def make_tool_message(payload, tool_call_id, status="success"):
    return ToolMessage(
        content=json.dumps(payload),
        tool_call_id=tool_call_id,
        name="evaluate_cold_chain_rules",
        status=status,
    )


def main():
    print("=" * 65)
    print("RULE EVIDENCE ISOLATION TEST")
    print("=" * 65)

    historical_result = {
        "status": "success",
        "telemetry_id": 100,
        "rule_results": [{"rule_id": "CC-001", "status": "triggered"}],
    }

    current_result = {
        "status": "success",
        "telemetry_id": 6,
        "summary": {
            "total_rules": 3,
            "triggered_count": 1,
            "not_triggered_count": 0,
            "not_evaluable_count": 2,
        },
        "rule_results": [
            {"rule_id": "CC-001", "status": "triggered"},
            {"rule_id": "CC-002", "status": "not_evaluable"},
            {"rule_id": "CC-003", "status": "not_evaluable"},
        ],
    }

    not_found_result = {
        "status": "not_found",
        "telemetry_id": 999999,
        "message": "No telemetry record found.",
    }

    failed_result = {
        "status": "error",
        "message": "Simulated database failure.",
    }

    messages = [
        # Historical evidence: must be excluded.
        make_tool_message(
            historical_result,
            "historical-call",
        ),

        # Current successful evaluation: must be included.
        make_tool_message(
            current_result,
            "current-call",
        ),

        # Current not-found result: must be excluded.
        make_tool_message(
            not_found_result,
            "not-found-call",
        ),

        # Current failed tool call: must be excluded.
        make_tool_message(
            failed_result,
            "failed-call",
            status="error",
        ),
    ]

    evidence = _collect_evidence(
        messages,
        turn_start_index=1,
    )

    rule_results = evidence["rule_results"]

    print("\nTEST 1 - Historical evidence isolation")

    assert len(rule_results) == 1
    assert rule_results[0]["telemetry_id"] == 6

    print("PASS - Historical telemetry ID 100 excluded.")

    print("\nTEST 2 - Current successful evaluation")

    assert rule_results[0]["summary"]["triggered_count"] == 1
    assert len(rule_results[0]["rule_results"]) == 3

    print("PASS - Complete structured evaluation preserved.")

    print("\nTEST 3 - Not-found result exclusion")

    assert all(
        result["telemetry_id"] != 999999
        for result in rule_results
    )

    print("PASS - Not-found result excluded.")

    print("\nTEST 4 - Failed tool result exclusion")

    assert len(rule_results) == 1

    print("PASS - Failed tool result excluded.")

    print("\nTEST 5 - Rule source attribution")

    expected_source = (
        "SQL Server: agent_views.vw_telemetry_overview "
        "+ ColdChain-AI deterministic SOP rule engine"
    )

    assert expected_source in evidence["sources"]

    print("PASS")

    print("\n" + "=" * 65)
    print("RULE EVIDENCE ISOLATION TEST: PASS")
    print("=" * 65)


if __name__ == "__main__":
    main()
