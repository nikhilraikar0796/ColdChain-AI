
from langchain_core.messages import HumanMessage, ToolMessage

from app.agents.graph import invoke_agent_graph

def main():
    question = (
        "What is cold-chain logistics? "
        "Explain its importance in simple terms."
    )

    initial_state = {
        "question": question,
        "intent": "general_question",
        "messages": [HumanMessage(content=question)],
        "sql_results": [],
        "sop_context": [],
        "rule_results": [],
        "answer": "",
        "sources": [],
        "errors": [],
    }

    print("========== DIRECT ANSWER TEST ==========")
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

    print("========== TOOL USAGE ==========")
    print(f"Tool calls requested: {len(tool_calls)}")
    print(f"Tool executions completed: {len(tool_messages)}")

    if tool_calls or tool_messages:
        raise AssertionError(
            "The agent unexpectedly called a SQL tool."
        )

    if not result["answer"]:
        raise AssertionError("The agent returned an empty answer.")

    print("\n========== FINAL AGENT ANSWER ==========")
    print(result["answer"])

    print("\nAGENT DIRECT ANSWER TEST: PASS")


if __name__ == "__main__":
    main()
