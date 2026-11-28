
"""Test all three SQL tools through the ColdChain-AI MCP server."""

import asyncio

from fastmcp import Client


async def main():
    client = Client("http://127.0.0.1:8001/mcp")

    sql_tests = [
        ("get_telemetry_overview", {"limit": 2}),
        ("get_tier2_escalation_candidates", {"limit": 2}),
        ("get_temperature_review_candidates", {"limit": 2}),
    ]

    async with client:
        for tool_name, arguments in sql_tests:
            print(f"\nTesting: {tool_name}")

            result = await client.call_tool(tool_name, arguments)

            if result.is_error:
                raise RuntimeError(
                    f"{tool_name} failed: {result}"
                )

            print("Status: PASSED")
            print("Result preview:")
            print(str(result.data)[:800])

    print("\nAll three SQL MCP tools passed.")


if __name__ == "__main__":
    asyncio.run(main())
