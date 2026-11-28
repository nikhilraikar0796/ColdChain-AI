
"""Test ColdChain-AI MCP tool discovery and remote invocation."""

import asyncio

from app.mcp.client import load_mcp_tools


async def main():
    tools = await load_mcp_tools()

    print("\nDiscovered MCP tools:")

    for tool in tools:
        print(f"- {tool.name} ({type(tool).__name__})")

    tool_map = {tool.name: tool for tool in tools}

    print("\nTesting remote deterministic rule evaluation...")

    result = await tool_map["evaluate_cold_chain_rules"].ainvoke(
        {"telemetry_id": 6}
    )

    print("\nRemote result:")
    print(str(result)[:2500])

    assert "CC-001" in str(result)
    assert "not_evaluable" in str(result)

    print("\nMCP client integration test PASSED")


if __name__ == "__main__":
    asyncio.run(main())
