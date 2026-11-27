
from uuid import uuid4

from langchain_core.messages import HumanMessage

from app.agents.graph import invoke_agent_graph


def main():
    print("=" * 70)
    print("LANGGRAPH MULTI-TOOL WORKFLOW INTEGRATION TEST")
    print("=" * 70)

    question = (
        "Perform a combined ColdChain-AI operational assessment. "
        "You MUST execute all three of these tool operations: "
        "1. Call get_telemetry_overview with limit=5 to retrieve "
        "actual operational telemetry. "
        "2. Call search_cold_chain_sop with query describing "
        "Tier 2 escalation, fresh-perishable temperature breaches, "
        "and Los Angeles/Long Beach port congestion diversion, "
        "using limit=3. "
        "3. Call evaluate_cold_chain_rules with telemetry_id=6. "
        "Keep these three evidence categories separate. "
        "The latest SQL overview records may not include telemetry "
        "ID 6. Never claim they describe ID 6 unless the ID matches. "
        "Explain the deterministic rule outcomes and relevant SOP "
        "procedures, including missing information and limitations. "
        "Do not claim that any operational action was executed. "
        "Do not provide recommended next actions unless explicitly requested."
    )

    initial_state = {
        "question": question,
        "intent": "multi_tool_operational_assessment",
        "messages": [
            HumanMessage(content=question)
        ],
    }

    result = invoke_agent_graph(
        initial_state,
        thread_id=f"multi-tool-test-{uuid4().hex}",
    )

    # Verify that all three expected tools were actually invoked.

    # Verify requested tool calls and their arguments.
    tool_calls = [
        call
        for message in result.get("messages", [])
        for call in getattr(message, "tool_calls", [])
    ]

    executed_tools = {
        message.name
        for message in result.get("messages", [])
        if getattr(message, "type", None) == "tool"
    }

    expected_arguments = {
        "get_telemetry_overview": {"limit": 5},
        "search_cold_chain_sop": {
            "limit": 3,
        },
        "evaluate_cold_chain_rules": {
            "telemetry_id": 6,
        },
    }

    for tool_name, expected_args in expected_arguments.items():
        matching_calls = [
            call for call in tool_calls
            if call.get("name") == tool_name
        ]

        assert matching_calls, (
            f"FAIL: {tool_name} was not requested."
        )

        assert any(
            all(
                call.get("args", {}).get(key) == value
                for key, value in expected_args.items()
            )
            for call in matching_calls
        ), (
            f"FAIL: {tool_name} was not called with "
            f"expected arguments {expected_args}."
        )

        assert tool_name in executed_tools, (
            f"FAIL: {tool_name} was requested but not executed."
        )

    invoked_tools = executed_tools


    expected_tools = {
        "get_telemetry_overview",
        "search_cold_chain_sop",
        "evaluate_cold_chain_rules",
    }

    missing_tools = expected_tools - invoked_tools

    assert not missing_tools, (
        f"FAIL: Expected tools were not invoked: {missing_tools}"
    )

    print("\nCONFIRMED TOOL INVOCATIONS:")
    for tool_name in sorted(invoked_tools):
        print("-", tool_name)

    sql_results = result.get("sql_results", [])
    sop_results = result.get("sop_results", [])
    sop_context = result.get("sop_context", [])
    rule_results = result.get("rule_results", [])
    sources = result.get("sources", [])
    answer = result.get("answer", "")

    print("\nTEST 1 - SQL telemetry evidence")

    assert sql_results, (
        "FAIL: No SQL telemetry records were collected."
    )

    print("PASS")
    print("SQL records collected:", len(sql_results))

    print("\nTEST 2 - Structured SOP evidence")

    assert sop_results, (
        "FAIL: No structured SOP evidence was collected."
    )

    assert sop_context, (
        "FAIL: SOP text context is missing."
    )

    print("PASS")
    print("SOP sections collected:", len(sop_results))

    for section in sop_results:
        print(
            "-",
            section.get("section_number"),
            section.get("section_title"),
            "| Similarity:",
            section.get("similarity_score"),
        )

    print("\nTEST 3 - Deterministic rule evidence")

    matching_evaluations = [
        evaluation
        for evaluation in rule_results
        if evaluation.get("telemetry_id") == 6
    ]

    assert matching_evaluations, (
        "FAIL: Rule evaluation for telemetry ID 6 is missing."
    )

    expected_statuses = {
        "CC-001": "triggered",
        "CC-002": "not_evaluable",
        "CC-003": "not_evaluable",
    }

    actual_statuses = {
        rule["rule_id"]: rule["status"]
        for evaluation in matching_evaluations
        for rule in evaluation.get("rule_results", [])
    }

    for rule_id, expected_status in expected_statuses.items():
        actual_status = actual_statuses.get(rule_id)

        assert actual_status == expected_status, (
            f"{rule_id}: expected {expected_status}, "
            f"received {actual_status}"
        )

        print(f"{rule_id}: {actual_status.upper()}")

    print("PASS")

    print("\nTEST 4 - Evidence source attribution")

    sql_source_found = any(
        "vw_telemetry_overview" in source
        for source in sources
    )

    sop_source_found = any(
        "Section" in source
        for source in sources
    )

    rule_source_found = any(
        "deterministic SOP rule engine" in source
        for source in sources
    )

    assert sql_source_found, "SQL source attribution missing."
    assert sop_source_found, "SOP source attribution missing."
    assert rule_source_found, "Rule source attribution missing."

    print("PASS")

    for source in sources:
        print("-", source)


    print("\nTEST 5 - Final answer")

    assert isinstance(answer, str) and answer.strip(), (
        "FAIL: Final answer is empty."
    )

    print("PASS")

    print("\nTEST 6 - Response validation diagnostics")

    response_status = result.get(
        "response_validation_status"
    )
    response_used_fallback = result.get(
        "response_used_fallback"
    )
    response_validation_issues = result.get(
        "response_validation_issues"
    )

    assert response_status in {"passed", "failed"}, (
        f"FAIL: Unexpected response validation status: "
        f"{response_status}"
    )

    assert isinstance(response_used_fallback, bool), (
        "FAIL: response_used_fallback must be Boolean."
    )

    assert isinstance(response_validation_issues, list), (
        "FAIL: response_validation_issues must be a list."
    )

    if response_status == "passed":
        assert response_used_fallback is False, (
            "FAIL: Passed validation must not use fallback."
        )

        assert not response_validation_issues, (
            "FAIL: Passed validation must not contain issues."
        )

    else:
        assert response_used_fallback is True, (
            "FAIL: Failed validation must use fallback."
        )

        assert response_validation_issues, (
            "FAIL: Failed validation must preserve issues."
        )

    print("PASS")
    print("Validation status:", response_status)
    print("Fallback used:", response_used_fallback)
    print("Validation issues:", response_validation_issues)


    print("\nAgent answer:")
    print(answer)

    print("\n" + "=" * 70)
    print("MULTI-TOOL WORKFLOW INTEGRATION TEST: PASS")
    print("=" * 70)


if __name__ == "__main__":
    main()
