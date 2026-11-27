
from app.agents.graph import (
    evidence_recovery_node,
    route_after_evidence_validation,
)


def main():
    print("=" * 65)
    print("EVIDENCE RECOVERY TEST")
    print("=" * 65)

    # Test 1: Generate targeted recovery instructions.
    state = {
        "required_evidence": ["sql", "sop", "rules"],
        "validated_evidence": ["sql"],
    }

    result = evidence_recovery_node(state)
    instruction = result["recovery_instruction"]

    assert "search_cold_chain_sop" in instruction
    assert "evaluate_cold_chain_rules" in instruction
    assert "sql tool" not in instruction.lower()
    assert "Never invent an ID" in instruction

    print("TEST 1 - Targeted recovery instructions: PASS")
    print("  Missing SOP and rules identified")
    print("  Existing SQL evidence excluded from recovery")

    # Test 2: No recovery instruction when evidence is complete.
    complete_result = evidence_recovery_node(
        {
            "required_evidence": ["sql", "sop", "rules"],
            "validated_evidence": ["sql", "sop", "rules"],
        }
    )

    assert complete_result["recovery_instruction"] == ""

    print("TEST 2 - No unnecessary recovery: PASS")

    # Test 3: First incomplete validation triggers recovery.
    assert route_after_evidence_validation(
        {
            "evidence_validation_status": "incomplete",
            "validation_attempts": 1,
        }
    ) == "recover"

    print("TEST 3 - First incomplete attempt routes to recovery: PASS")

    # Test 4: Second incomplete validation proceeds to response.
    assert route_after_evidence_validation(
        {
            "evidence_validation_status": "incomplete",
            "validation_attempts": 2,
        }
    ) == "response"

    print("TEST 4 - Recovery limit enforced: PASS")

    # Test 5: Complete evidence proceeds directly to response.
    assert route_after_evidence_validation(
        {
            "evidence_validation_status": "complete",
            "validation_attempts": 1,
        }
    ) == "response"

    print("TEST 5 - Complete evidence bypasses recovery: PASS")

    print("=" * 65)
    print("EVIDENCE RECOVERY TEST: PASS")
    print("=" * 65)


if __name__ == "__main__":
    main()
