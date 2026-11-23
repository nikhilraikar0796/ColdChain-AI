
from langchain_core.messages import ToolMessage

from app.agents.nodes import _collect_evidence


def main():
    print("========== TURN EVIDENCE ISOLATION TESTS ==========")

    # Historical tool messages from an earlier turn.
    old_sql = ToolMessage(
        content='[{"record_id": 101, "risk_classification": "High Risk"}]',
        tool_call_id="old-sql-call",
        name="get_tier2_escalation_candidates",
    )

    old_sop = ToolMessage(
        content=(
            '[{"source": "Old SOP", "version": "1.0", '
            '"section_number": "1", "section_title": "Old Section", '
            '"content": "Old SOP instruction"}]'
        ),
        tool_call_id="old-sop-call",
        name="search_cold_chain_sop",
    )

    # Current-turn tool messages.
    current_sql = ToolMessage(
        content='[{"record_id": 202, "risk_classification": "Medium Risk"}]',
        tool_call_id="current-sql-call",
        name="get_tier2_escalation_candidates",
    )

    current_sop = ToolMessage(
        content=(
            '[{"source": "Current SOP", "version": "2.0", '
            '"section_number": "2", "section_title": "Current Section", '
            '"content": "Current SOP instruction"}]'
        ),
        tool_call_id="current-sop-call",
        name="search_cold_chain_sop",
    )

    messages = [
        old_sql,
        old_sop,
        current_sql,
        current_sop,
    ]

    # The first two messages belong to an earlier turn.
    evidence = _collect_evidence(
        messages,
        turn_start_index=2,
    )

    # TEST 1: Historical SQL evidence excluded.
    assert len(evidence["sql_results"]) == 1
    assert evidence["sql_results"][0]["record_id"] == 202

    print("TEST 1 - Historical SQL evidence excluded: PASS")

    # TEST 2: Historical SOP evidence excluded.
    assert len(evidence["sop_context"]) == 1
    assert evidence["sop_context"][0] == "Current SOP instruction"

    print("TEST 2 - Historical SOP evidence excluded: PASS")

    # TEST 3: Current-turn source metadata preserved.
    assert len(evidence["sources"]) == 2
    assert any("Current SOP" in source for source in evidence["sources"])
    assert any("vw_tier2_escalation_candidates" in source for source in evidence["sources"])

    print("TEST 3 - Current-turn sources preserved: PASS")

    # TEST 4: No historical source metadata leaks.
    assert not any("Old SOP" in source for source in evidence["sources"])

    print("TEST 4 - Historical source metadata excluded: PASS")

    # TEST 5: Empty current turn produces no evidence.
    empty_evidence = _collect_evidence(
        messages,
        turn_start_index=len(messages),
    )

    assert empty_evidence["sql_results"] == []
    assert empty_evidence["sop_context"] == []
    assert empty_evidence["sources"] == []

    print("TEST 5 - Empty current turn has no evidence: PASS")

    print("\nALL TURN EVIDENCE ISOLATION TESTS: PASS")


if __name__ == "__main__":
    main()
