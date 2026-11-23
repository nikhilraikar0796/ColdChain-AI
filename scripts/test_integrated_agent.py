
from langchain_core.messages import HumanMessage, ToolMessage

from app.agents.graph import invoke_agent_graph


TEST_CASES = [
    {
        "name": "SOP-ONLY QUESTION",
        "question": (
            "According to the official SOP, what should "
            "the dispatcher do when fresh perishable cargo "
            "exceeds 4 degrees Celsius?"
        ),
        "expected_tools": {
            "search_cold_chain_sop",
        },
    },
    {
        "name": "SQL-ONLY QUESTION",
        "question": (
            "Retrieve the latest 3 Tier 2 escalation "
            "candidates from the operational database. "
            "Show their telemetry IDs and delay probabilities."
        ),
        "expected_tools": {
            "get_tier2_escalation_candidates",
        },
    },
    {
        "name": "COMBINED SQL + SOP QUESTION",
        "question": (
            "Retrieve the latest 3 temperature review "
            "candidates from the database. Using the official "
            "SOP, explain what the dispatcher should do when "
            "fresh perishable cargo exceeds 4 degrees Celsius. "
            "Also explain whether these records can be "
            "confirmed as fresh-perishable breaches when "
            "cargo category is unavailable."
        ),
        "expected_tools": {
            "get_temperature_review_candidates",
            "search_cold_chain_sop",
        },
    },
]


def run_test(test_case):
    print("\n" + "=" * 60)
    print(test_case["name"])
    print("=" * 60)

    print("\nQuestion:")
    print(test_case["question"])

    initial_state = {
        "question": test_case["question"],
        "intent": "",
        "messages": [
            HumanMessage(content=test_case["question"])
        ],
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    result = invoke_agent_graph(initial_state)

    selected_tools = set()
    executed_tools = set()

    for message in result.get("messages", []):
        for tool_call in getattr(
            message,
            "tool_calls",
            [],
        ):
            selected_tools.add(tool_call["name"])

        if isinstance(message, ToolMessage):
            executed_tools.add(message.name)

    print("\nTOOLS SELECTED BY GROQ:")
    for name in sorted(selected_tools):
        print("-", name)

    print("\nTOOLS EXECUTED:")
    for name in sorted(executed_tools):
        print("-", name)

    print("\nFINAL AGENT ANSWER:")
    print(result.get("answer", ""))

    expected_tools = test_case["expected_tools"]

    missing_tools = expected_tools - executed_tools

    if missing_tools:
        raise AssertionError(
            "Expected tools were not executed: "
            + ", ".join(sorted(missing_tools))
        )

    if not result.get("answer", "").strip():
        raise AssertionError(
            "Agent returned an empty final answer."
        )

    print("\nRESULT: PASS")


def main():
    print("========== INTEGRATED AGENT TEST ==========")

    for test_case in TEST_CASES:
        run_test(test_case)

    print("\nALL INTEGRATED AGENT TESTS: PASS")


if __name__ == "__main__":
    main()
