
import json

from langchain_core.messages import ToolMessage

from app.agents.graph import evidence_validation_node


def make_tool_message(name, content, tool_call_id):
    return ToolMessage(
        name=name,
        content=json.dumps(content),
        tool_call_id=tool_call_id,
    )


def main():
    print("=" * 65)
    print("EVIDENCE VALIDATION NODE TEST")
    print("=" * 65)

    # Historical evidence: must not count towards this turn.
    historical_sql = make_tool_message(
        "get_telemetry_overview",
        [{"telemetry_id": 100}],
        "historical-call",
    )

    # Current-turn SQL evidence.
    current_sql = make_tool_message(
        "get_telemetry_overview",
        [{"telemetry_id": 32065}],
        "sql-call",
    )

    # Current-turn SOP evidence.
    current_sop = make_tool_message(
        "search_cold_chain_sop",
        [
            {
                "source": "Cold_Chain_Incident_SOP_v2.md",
                "document_type": "SOP",
                "version": "2.4",
                "effective_date": "2026-01-01",
                "section_number": "1",
                "section_title": "Temperature Control",
                "similarity_score": 0.8,
                "content": "Maintain fresh perishables at 0-4 C.",
            }
        ],
        "sop-call",
    )

    # Current-turn deterministic rule evidence.
    current_rules = make_tool_message(
        "evaluate_cold_chain_rules",
        {
            "status": "success",
            "telemetry_id": 6,
            "summary": {
                "triggered": 1,
                "not_triggered": 0,
                "not_evaluable": 2,
            },
            "rule_results": [
                {
                    "rule_id": "CC-001",
                    "status": "triggered",
                    "severity": "High",
                }
            ],
        },
        "rules-call",
    )

    messages = [
        historical_sql,
        current_sql,
        current_sop,
        current_rules,
    ]

    # Test 1: All required evidence is available.
    result = evidence_validation_node(
        {
            "messages": messages,
            "turn_start_index": 1,
            "required_evidence": ["sql", "sop", "rules"],
            "validation_attempts": 0,
            "errors": [],
        }
    )

    assert result["evidence_validation_status"] == "complete"
    assert set(result["validated_evidence"]) == {
        "sql", "sop", "rules"
    }
    assert len(result["sql_results"]) == 1
    assert result["sql_results"][0]["telemetry_id"] == 32065
    assert len(result["sop_results"]) == 1
    assert len(result["rule_results"]) == 1
    assert result["rule_results"][0]["telemetry_id"] == 6
    assert result["validation_attempts"] == 1

    print("TEST 1 - Complete evidence validation: PASS")
    print("  SQL evidence:", len(result["sql_results"]))
    print("  SOP evidence:", len(result["sop_results"]))
    print("  Rule evidence:", len(result["rule_results"]))
    print("  Historical evidence excluded: PASS")


    # Test 2: Missing evidence must trigger recovery first.
    incomplete_result = evidence_validation_node(
        {
            "messages": [current_sql],
            "turn_start_index": 0,
            "required_evidence": ["sql", "sop", "rules"],
            "validation_attempts": 0,
            "errors": [],
        }
    )

    assert incomplete_result["evidence_validation_status"] == "incomplete"
    assert incomplete_result["validated_evidence"] == ["sql"]
    assert incomplete_result["validation_attempts"] == 1
    assert incomplete_result["errors"] == []

    print("TEST 2A - First validation detects missing evidence: PASS")
    print("  Validated:", incomplete_result["validated_evidence"])
    print("  Recovery required: SOP and rules")

    # Test 2B: Missing evidence after recovery must be reported.
    final_incomplete_result = evidence_validation_node(
        {
            "messages": [current_sql],
            "turn_start_index": 0,
            "required_evidence": ["sql", "sop", "rules"],
            "validation_attempts": incomplete_result["validation_attempts"],
            "errors": incomplete_result["errors"],
        }
    )

    assert final_incomplete_result["evidence_validation_status"] == "incomplete"
    assert final_incomplete_result["validated_evidence"] == ["sql"]
    assert final_incomplete_result["validation_attempts"] == 2
    assert (
        "Required evidence was not retrieved after recovery: rules, sop"
        in final_incomplete_result["errors"]
    )

    print("TEST 2B - Final missing evidence detection: PASS")
    print("  Final errors:", final_incomplete_result["errors"])


    print("=" * 65)
    print("EVIDENCE VALIDATION NODE TEST: PASS")
    print("=" * 65)


if __name__ == "__main__":
    main()
