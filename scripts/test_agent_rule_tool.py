
from uuid import uuid4

from langchain_core.messages import HumanMessage

from app.agents.graph import invoke_agent_graph


def main():
    print("=" * 65)
    print("LANGGRAPH RULE TOOL INTEGRATION TEST")
    print("=" * 65)


    question = (
        "Evaluate all deterministic ColdChain-AI SOP rules for "
        "telemetry record ID 6. You must call the "
        "evaluate_cold_chain_rules tool with telemetry_id=6. "
        "Explain each rule outcome, supporting evidence and "
        "limitations. This is an evaluation-only request. "
        "Do not provide recommendations, operational next steps, "
        "interventions, escalations or diversion advice."
    )


    initial_state = {
        "question": question,
        "intent": "deterministic_rule_evaluation",
        "messages": [
            HumanMessage(content=question)
        ],
    }

    result = invoke_agent_graph(
        initial_state,
        thread_id=f"rule-test-{uuid4().hex}",
    )

    rule_results = result.get("rule_results", [])
    sources = result.get("sources", [])
    answer = result.get("answer", "")
    messages = result.get("messages", [])

    # Extract requested tool calls from AI messages.
    tool_calls = [
        tool_call
        for message in messages
        for tool_call in getattr(message, "tool_calls", [])
    ]

    # Extract tools that actually returned a ToolMessage.
    executed_tools = [
        message.name
        for message in messages
        if getattr(message, "type", None) == "tool"
    ]

    print("\nTEST 1 - Correct deterministic tool selection")

    rule_calls = [
        call
        for call in tool_calls
        if call.get("name") == "evaluate_cold_chain_rules"
    ]

    assert rule_calls, (
        "FAIL: evaluate_cold_chain_rules was not called."
    )

    assert len(rule_calls) == 1, (
        f"FAIL: Expected one rule-tool call, got {len(rule_calls)}."
    )

    rule_arguments = rule_calls[0].get("args", {})

    assert rule_arguments.get("telemetry_id") == 6, (
        "FAIL: Rule tool was not called with telemetry_id=6. "
        f"Received: {rule_arguments}"
    )

    print("PASS")
    print("Requested tool: evaluate_cold_chain_rules")
    print("Arguments:", rule_arguments)

    print("\nTEST 2 - No unnecessary SQL or SOP tool calls")

    forbidden_tools = {
        "get_telemetry_overview",
        "get_tier2_escalation_candidates",
        "get_temperature_review_candidates",
        "search_cold_chain_sop",
    }

    requested_tool_names = {
        call.get("name")
        for call in tool_calls
    }

    executed_tool_names = set(executed_tools)

    unnecessary_calls = (
        requested_tool_names | executed_tool_names
    ) & forbidden_tools

    assert not unnecessary_calls, (
        "FAIL: Unexpected SQL/SOP tools were called: "
        f"{sorted(unnecessary_calls)}"
    )

    assert "evaluate_cold_chain_rules" in executed_tool_names, (
        "FAIL: Rule tool call was not executed successfully."
    )

    print("PASS")
    print("Executed tools:", executed_tools)

    print("\nTEST 3 - Rule results returned")

    assert rule_results, (
        "FAIL: Agent did not return structured rule results."
    )

    print("PASS")
    print("Telemetry ID:", rule_results[0].get("telemetry_id"))

    print("\nTEST 4 - Expected rule outcomes")

    expected_statuses = {
        "CC-001": "triggered",
        "CC-002": "not_evaluable",
        "CC-003": "not_evaluable",
    }

    actual_statuses = {}

    for evaluation in rule_results:
        for rule in evaluation.get("rule_results", []):
            actual_statuses[rule["rule_id"]] = rule["status"]
            print(
                f'{rule["rule_id"]}: '
                f'{rule["status"].upper()}'
            )

    for rule_id, expected_status in expected_statuses.items():
        actual_status = actual_statuses.get(rule_id)

        assert actual_status == expected_status, (
            f"{rule_id}: expected {expected_status}, "
            f"received {actual_status}"
        )

    print("PASS")

    print("\nTEST 5 - Rule-engine source attribution")

    rule_source_found = any(
        "deterministic SOP rule engine" in source
        for source in sources
    )

    assert rule_source_found, (
        "FAIL: Rule-engine source missing from sources."
    )

    print("PASS")
    print("Sources:")
    for source in sources:
        print("-", source)

    print("\nTEST 6 - Final answer generated")

    assert isinstance(answer, str) and answer.strip(), (
        "FAIL: Agent did not generate a final answer."
    )


    print("PASS")

    print("\nTEST 7 - No unsolicited operational recommendations")

    forbidden_phrases = [
        "we recommend",
        "i recommend",
        "should consider escalation",
        "recommended next steps",
        "next steps:",
        "you should escalate",
        "you should divert",
    ]

    answer_lower = answer.lower()

    detected_phrases = [
        phrase
        for phrase in forbidden_phrases
        if phrase in answer_lower
    ]

    assert not detected_phrases, (
        "FAIL: Unsolicited recommendations detected: "
        f"{detected_phrases}"
    )

    print("PASS")

    print("\nTEST 8 - Correct telemetry terminology")

    assert "high-risk shipment" not in answer_lower, (
        "FAIL: The answer incorrectly describes a telemetry "
        "record as a verified shipment."
    )

    print("PASS")

    print("\nTEST 9 - Missing business attributes disclosed")

    assert "cargo_category" in answer_lower, (
        "FAIL: Missing cargo_category limitation not disclosed."
    )

    assert "port_name" in answer_lower, (
        "FAIL: Missing port_name limitation not disclosed."
    )

    print("PASS")

    print("\nAgent answer:")
    print(answer)

    print("\n" + "=" * 65)
    print("LANGGRAPH RULE TOOL INTEGRATION TEST: PASS")
    print("=" * 65)



if __name__ == "__main__":
    main()
