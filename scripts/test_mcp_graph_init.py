
import asyncio

from app.mcp.client import load_mcp_tools
from app.agents.graph import initialize_mcp_agent_graph


async def main():
    print("Discovering MCP tools...")

    tools = await load_mcp_tools()

    print("Discovered MCP tools:", len(tools))

    print("Initializing MCP-enabled graph...")

    graph = initialize_mcp_agent_graph(tools)

    print("MCP graph initialized:", graph is not None)
    print("Graph supports ainvoke:", callable(graph.ainvoke))
    print("Graph supports aget_state:", callable(graph.aget_state))


if __name__ == "__main__":
    asyncio.run(main())
