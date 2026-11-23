
from langchain_core.messages import HumanMessage, ToolMessage

from app.agents.graph import invoke_agent_graph


def main():
    question = (
        "Retrieve the latest 3 telemetry records from the database. "
        "Summarize their temperature, risk classification, "
        "and delay probability."
    )

    initial_state = {
        "question": question,
        "intent": "telemetry_query",
        "messages": [
            HumanMessage(content=question)
        ],
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    print("========== AGENT TOOL-CALLING TEST ==========")
    print("Sending question to Groq...\n")

    result = invoke_agent_graph(initial_state)

    tool_calls = [
        call
        for message in result.get("messages", [])
        for call in getattr(message, "tool_calls", [])
    ]

    tool_messages = [
        message
        for message in result.get("messages", [])
        if isinstance(message, ToolMessage)
    ]

    print("========== TOOL SELECTION ==========")

    for call in tool_calls:
        print(f"Tool selected: {call['name']}")
        print(f"Arguments: {call['args']}")

    print(f"\nTool executions completed: {len(tool_messages)}")

    for message in tool_messages:
        print(f"Executed tool: {message.name}")

    # 1. Validate telemetry tool selection.
    telemetry_calls = [
        call
        for call in tool_calls
        if call["name"] == "get_telemetry_overview"
    ]

    if not telemetry_calls:
        raise AssertionError(
            "Groq did not select the telemetry overview tool."
        )

    # 2. Validate tool arguments.
    if telemetry_calls[0]["args"].get("limit") != 3:
        raise AssertionError(
            "Expected telemetry tool limit to be 3."
        )

    # 3. Validate tool execution.
    executed_telemetry_tools = [
        message
        for message in tool_messages
        if message.name == "get_telemetry_overview"
    ]

    if not executed_telemetry_tools:
        raise AssertionError(
            "Telemetry overview tool was not executed."
        )

    # 4. Validate SQL evidence.
    sql_results = result.get("sql_results", [])

    if len(sql_results) != 3:
        raise AssertionError(
            f"Expected 3 SQL records, got {len(sql_results)}."
        )

    # 5. Validate agent error state.
    errors = result.get("errors", [])

    if errors:
        raise AssertionError(
            f"Agent reported errors: {errors}"
        )

    # 6. Validate final answer.
    print("\n========== FINAL AGENT ANSWER ==========")

    answer = result.get("answer", "")

    if not answer.strip():
        raise AssertionError(
            "Agent returned an empty final answer."
        )

    print(answer)

    print("\n========== VALIDATION SUMMARY ==========")
    print("Telemetry tool selected: PASS")
    print("Tool argument limit = 3: PASS")
    print("Telemetry tool executed: PASS")
    print("Exactly 3 SQL records retrieved: PASS")
    print("Agent error state: CLEAR")
    print("Final answer generated: PASS")

    print("\nAGENT SQL TOOL-CALLING TEST: PASS")


if __name__ == "__main__":
    main()
