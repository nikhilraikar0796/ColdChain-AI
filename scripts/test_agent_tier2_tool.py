
from langchain_core.messages import HumanMessage, ToolMessage

from app.agents.graph import invoke_agent_graph


def main():
    question = (
        "Retrieve the latest 3 Tier 2 escalation candidates. "
        "Explain their risk classification, delay probability, "
        "and whether the escalation condition was met."
    )

    initial_state = {
        "question": question,
        "intent": "tier2_escalation_query",
        "messages": [HumanMessage(content=question)],
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    print("========== TIER 2 TOOL-CALLING TEST ==========")
    print("Sending question to Groq...\n")

    result = invoke_agent_graph(initial_state)

    tool_calls = [
        call
        for message in result["messages"]
        for call in getattr(message, "tool_calls", [])
    ]

    tool_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    ]

    print("========== TOOL SELECTION ==========")

    for call in tool_calls:
        print(f"Tool selected: {call['name']}")
        print(f"Arguments: {call['args']}")

    print(f"\nTool executions completed: {len(tool_messages)}")

    for message in tool_messages:
        print(f"Executed tool: {message.name}")

    expected_tool = "get_tier2_escalation_candidates"

    if not any(call["name"] == expected_tool for call in tool_calls):
        raise AssertionError(
            f"Groq did not select {expected_tool}."
        )

    if not tool_messages:
        raise AssertionError("No SQL tool was executed.")

    print("\n========== FINAL AGENT ANSWER ==========")
    print(result["answer"])

    print("\nAGENT TIER 2 TOOL-CALLING TEST: PASS")


if __name__ == "__main__":
    main()
