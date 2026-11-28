
"""Standalone MCP server for ColdChain-AI."""

import json
from typing import Any

from fastmcp import FastMCP

from app.db.tools import (
    get_telemetry_overview as telemetry_tool,
    get_tier2_escalation_candidates as tier2_tool,
    get_temperature_review_candidates as temperature_tool,
)
from app.rag.tools import search_cold_chain_sop as sop_tool
from app.rules.tools import evaluate_cold_chain_rules as rules_tool


def serialize_result(result: Any) -> str:
    """Convert existing tool output into MCP-compatible text."""
    if isinstance(result, str):
        return result

    return json.dumps(result, default=str, ensure_ascii=False)


def get_telemetry_overview(limit: int = 20) -> str:
    """Retrieve the latest operational cold-chain telemetry records."""
    return serialize_result(telemetry_tool.invoke({"limit": limit}))


def get_tier2_escalation_candidates(limit: int = 20) -> str:
    """Retrieve records identified as Tier 2 escalation candidates."""
    return serialize_result(tier2_tool.invoke({"limit": limit}))


def get_temperature_review_candidates(limit: int = 20) -> str:
    """Retrieve records requiring temperature-related review."""
    return serialize_result(temperature_tool.invoke({"limit": limit}))


def search_cold_chain_sop(query: str, limit: int = 3) -> str:
    """Search the official ColdChain-AI Standard Operating Procedure."""
    return serialize_result(
        sop_tool.invoke({"query": query, "limit": limit})
    )


def evaluate_cold_chain_rules(telemetry_id: int) -> str:
    """Evaluate deterministic ColdChain-AI SOP rules for a telemetry record."""
    return serialize_result(
        rules_tool.invoke({"telemetry_id": telemetry_id})
    )


mcp = FastMCP(
    name="ColdChain-AI MCP Server",
    instructions=(
        "Provides read-only telemetry access, official SOP retrieval, "
        "and deterministic incident-rule evaluation."
    ),
    tools=[
        get_telemetry_overview,
        get_tier2_escalation_candidates,
        get_temperature_review_candidates,
        search_cold_chain_sop,
        evaluate_cold_chain_rules,
    ],
)


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001,
        path="/mcp",
    )
