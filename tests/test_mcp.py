"""Tests for MCP server."""

from starfleet.mcp_server import mcp


def test_mcp_server_exists() -> None:
    """MCP server instance exists."""
    assert mcp is not None
