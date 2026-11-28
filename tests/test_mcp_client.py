
import asyncio
from types import SimpleNamespace

import pytest

import app.mcp.client as mcp_client


EXPECTED_TOOLS = sorted(mcp_client.EXPECTED_MCP_TOOLS)


class FakeMCPAdapter:
    tools = []

    def __init__(self, server_url):
        self.server_url = server_url

    async def list_tools(self, cache_mode):
        return self.tools


def make_tools(names):
    return [
        SimpleNamespace(name=name)
        for name in names
    ]


def test_accepts_exact_approved_tool_allowlist(monkeypatch):
    FakeMCPAdapter.tools = make_tools(EXPECTED_TOOLS)

    monkeypatch.setattr(
        mcp_client,
        "MCPAdapter",
        FakeMCPAdapter,
    )

    tools = asyncio.run(mcp_client.load_mcp_tools())

    assert sorted(tool.name for tool in tools) == EXPECTED_TOOLS


def test_rejects_missing_required_tool(monkeypatch):
    FakeMCPAdapter.tools = make_tools(EXPECTED_TOOLS[:-1])

    monkeypatch.setattr(
        mcp_client,
        "MCPAdapter",
        FakeMCPAdapter,
    )

    with pytest.raises(RuntimeError, match="missing required tools"):
        asyncio.run(mcp_client.load_mcp_tools())


def test_rejects_unexpected_extra_tool(monkeypatch):
    FakeMCPAdapter.tools = make_tools(
        EXPECTED_TOOLS + ["delete_database_records"]
    )

    monkeypatch.setattr(
        mcp_client,
        "MCPAdapter",
        FakeMCPAdapter,
    )

    with pytest.raises(RuntimeError, match="unexpected tools"):
        asyncio.run(mcp_client.load_mcp_tools())


def test_rejects_duplicate_tool_names(monkeypatch):
    FakeMCPAdapter.tools = make_tools(
        EXPECTED_TOOLS + [EXPECTED_TOOLS[0]]
    )

    monkeypatch.setattr(
        mcp_client,
        "MCPAdapter",
        FakeMCPAdapter,
    )

    with pytest.raises(RuntimeError, match="duplicate tool names"):
        asyncio.run(mcp_client.load_mcp_tools())
