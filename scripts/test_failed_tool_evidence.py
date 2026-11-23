
from langchain_core.messages import ToolMessage

from app.agents.nodes import _collect_evidence


def make_tool_message(
    name: str,
    content: str,
    status: str = "success",
) -> ToolMessage:
    return ToolMessage(
        content=content,
        name=name,
        tool_call_id=f"test-{name}",
        status=status,
    )


def test_failed_sql_tool_is_excluded():
    messages = [
        make_tool_message(
            name="get_telemetry_overview",
            content="Database connection failed",
            status="error",
        )
    ]

    evidence = _collect_evidence(messages)

    assert evidence["sql_results"] == []
    assert evidence["sop_context"] == []
    assert evidence["sources"] == []

    print("TEST 1 - Failed SQL tool excluded: PASS")


def test_failed_sop_tool_is_excluded():
    messages = [
        make_tool_message(
            name="search_cold_chain_sop",
            content="Vector store unavailable",
            status="error",
        )
    ]

    evidence = _collect_evidence(messages)

    assert evidence["sql_results"] == []
    assert evidence["sop_context"] == []
    assert evidence["sources"] == []

    print("TEST 2 - Failed SOP tool excluded: PASS")


def test_successful_evidence_preserved_with_failure():
    messages = [
        make_tool_message(
            name="get_temperature_review_candidates",
            content=(
                '[{"telemetry_id": 32065, '
                '"iot_temperature": 18.8}]'
            ),
        ),
        make_tool_message(
            name="search_cold_chain_sop",
            content=(
                '[{"source": "Cold_Chain_Incident_SOP_v2.md", '
                '"version": "2.4", '
                '"section_number": "1", '
                '"section_title": "Temperature Control", '
                '"content": "Contact the driver and restart '
                'auxiliary cooling."}]'
            ),
        ),
        make_tool_message(
            name="get_telemetry_overview",
            content="Simulated database failure",
            status="error",
        ),
    ]

    evidence = _collect_evidence(messages)

    assert len(evidence["sql_results"]) == 1
    assert evidence["sql_results"][0]["telemetry_id"] == 32065

    assert len(evidence["sop_context"]) == 1
    assert "restart auxiliary cooling" in evidence["sop_context"][0]

    assert len(evidence["sources"]) == 2

    assert any(
        "vw_temperature_review_candidates" in source
        for source in evidence["sources"]
    )

    assert any(
        "Cold_Chain_Incident_SOP_v2.md" in source
        for source in evidence["sources"]
    )

    assert not any(
        "vw_telemetry_overview" in source
        for source in evidence["sources"]
    )

    print(
        "TEST 3 - Successful evidence preserved while "
        "failed tool excluded: PASS"
    )


def main():
    print("========== FAILED TOOL EVIDENCE TESTS ==========")

    test_failed_sql_tool_is_excluded()
    test_failed_sop_tool_is_excluded()
    test_successful_evidence_preserved_with_failure()

    print("\nALL FAILED TOOL EVIDENCE TESTS: PASS")


if __name__ == "__main__":
    main()
