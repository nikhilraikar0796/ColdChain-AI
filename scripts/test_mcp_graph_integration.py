
import asyncio

from langchain_core.messages import HumanMessage

from app.mcp.client import load_mcp_tools
from app.agents.graph import (
    initialize_mcp_agent_graph,
    ainvoke_agent_graph,
)


async def main():
    print("1. Connecting to MCP server...")

    tools = await load_mcp_tools()
    print(f"   Discovered {len(tools)} MCP tools.")
    print("   Available tools:", [tool.name for tool in tools])

    print("\n2. Initializing MCP-enabled graph...")
    initialize_mcp_agent_graph(tools)

    question = (
        "Evaluate the deterministic cold-chain incident rules "
        "for telemetry_id 6. Report the exact status of each rule "
        "and supporting evidence. Do not invent missing data."
    )

    state = {
        "question": question,
        "intent": "evaluation",
        "messages": [HumanMessage(content=question)],
    }

    print("\n3. Invoking MCP-enabled graph...")

    result = await ainvoke_agent_graph(
        state,
        thread_id="mcp-graph-integration-diagnostic-6",
    )

    print("\n4. Complete returned message history:")

    for index, message in enumerate(result.get("messages", [])):
        print(f"\n--- Message {index + 1} ---")
        print("Type:", type(message).__name__)
        print("Name:", getattr(message, "name", None))
        print("Content:", str(message.content)[:3000])
        print("Tool calls:", getattr(message, "tool_calls", None))
        print("Tool call ID:", getattr(message, "tool_call_id", None))

    print("\n5. Evidence validation:")
    print("Required:", result.get("required_evidence"))
    print("Validated:", result.get("validated_evidence"))
    print("Errors:", result.get("evidence_validation_errors"))
    print("Attempts:", result.get("evidence_validation_attempts"))

    print("\n6. Diagnostic completed.")


if __name__ == "__main__":
    asyncio.run(main())
