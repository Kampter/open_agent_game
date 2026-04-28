"""MCP server for Starfleet game agent."""

from mcp.server.fastmcp import FastMCP

from starfleet.agent.agent import StarfleetAgent
from starfleet.client.game_client import GameClient

mcp = FastMCP("starfleet")

# Global instances (initialized on first use)
_agent: StarfleetAgent | None = None
_client: GameClient | None = None


def _get_agent() -> StarfleetAgent:
    """Lazy-init the agent."""
    global _agent
    if _agent is None:
        _agent = StarfleetAgent()
    return _agent


def _get_client() -> GameClient:
    """Lazy-init the client."""
    global _client
    if _client is None:
        _client = GameClient()
    return _client


@mcp.tool()
async def game_command(command: str) -> str:
    """
    Execute a game command using natural language.
    Examples: "upgrade metal mine", "build 5 fighters", "show my base status"
    """
    agent = _get_agent()
    client = _get_client()
    result = await agent.process_command(command, client)
    return result


@mcp.tool()
async def game_status() -> str:
    """Get a quick summary of base status."""
    client = _get_client()
    status = await client.get_base_status()
    resources = status.get("resources", {})
    buildings = status.get("buildings", {})
    lines = [
        f"Base: {status.get('name', 'Unknown')}",
        (
            f"Resources: M:{resources.get('metal', 0):.0f} "
            f"C:{resources.get('crystal', 0):.0f} "
            f"D:{resources.get('deuterium', 0):.0f}"
        ),
        "Buildings:",
    ]
    for btype, info in buildings.items():
        level = info.get("level", 0)
        upgrading = " (upgrading)" if info.get("upgrading") else ""
        lines.append(f"  {btype}: L{level}{upgrading}")
    return "\n".join(lines)


@mcp.tool()
async def game_events() -> str:
    """Get recent events and notifications."""
    return "Events: (MVP — check base status for completions)"


def main() -> None:
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
