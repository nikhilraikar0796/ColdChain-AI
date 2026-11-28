
"""MCP client for discovering ColdChain-AI tools through LangChain."""

import logging
import os

from langchain.mcp import MCPAdapter
from langchain_core.tools import BaseTool


logger = logging.getLogger(__name__)

MCP_SERVER_URL = os.getenv(
    "COLDCHAIN_MCP_URL",
    "http://127.0.0.1:8001/mcp",
)

EXPECTED_MCP_TOOLS = {
    "get_telemetry_overview",
    "get_tier2_escalation_candidates",
    "get_temperature_review_candidates",
    "search_cold_chain_sop",
    "evaluate_cold_chain_rules",
}


async def load_mcp_tools() -> list[BaseTool]:
    """Discover and return the required LangChain tools from the MCP server."""

    logger.info("Connecting to ColdChain-AI MCP server: %s", MCP_SERVER_URL)

    adapter = MCPAdapter(MCP_SERVER_URL)

    tools = await adapter.list_tools(cache_mode="refresh")

    discovered_names = {tool.name for tool in tools}

    missing_tools = EXPECTED_MCP_TOOLS - discovered_names
    unexpected_duplicates = (
        len([tool.name for tool in tools]) != len(discovered_names)
    )

    if missing_tools:
        raise RuntimeError(
            "MCP server is missing required tools: "
            + ", ".join(sorted(missing_tools))
        )

    unexpected_tools = discovered_names - EXPECTED_MCP_TOOLS

    if unexpected_tools:
        raise RuntimeError(
            "MCP server returned unexpected tools: "
            + ", ".join(sorted(unexpected_tools))
        )

    if unexpected_duplicates:
        raise RuntimeError(
            "MCP server returned duplicate tool names."
        )

    logger.info(
        "Successfully discovered %d ColdChain-AI MCP tools.",
        len(tools),
    )

    return tools
