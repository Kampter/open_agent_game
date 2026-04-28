"""MCP server for Starfleet game — pure tool mode (no OpenAI agent)."""

import json
import logging
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from starfleet.client.game_client import GameClient

mcp = FastMCP("starfleet")

# Global client instance (initialized on first use)
_client: GameClient | None = None

logger = logging.getLogger("starfleet.mcp")


def _get_client() -> GameClient:
    """Lazy-init the GameClient."""
    global _client
    if _client is None:
        _client = GameClient()
    return _client


def _format_result(tool_name: str, result: dict) -> str:
    """Format tool result with TOOL_CALL/TOOL_RESULT markers."""
    return (
        f"[TOOL_CALL] {tool_name}\n"
        f"[TOOL_RESULT]\n"
        f"```json\n{json.dumps(result, indent=2, ensure_ascii=False)}\n```"
    )


def _format_error(
    tool_name: str, error: Exception, suggestion: str = ""
) -> str:
    """Format structured error response for LLM self-correction."""
    error_data: dict[str, object] = {
        "isError": True,
        "error": type(error).__name__,
        "message": str(error),
    }
    if suggestion:
        error_data["suggestion"] = suggestion
    return (
        f"[TOOL_CALL] {tool_name}\n"
        f"[TOOL_RESULT] ERROR\n"
        f"```json\n{json.dumps(error_data, indent=2, ensure_ascii=False)}\n```"
    )


@mcp.tool()
async def starfleet_register(
    username: Annotated[str, Field(description="Unique player name, 1-32 characters")],
) -> str:
    """
    Register a new player account and receive an API key.

    Use this when: the player says they want to start playing, create an
    account, register, or any onboarding request. Also when the player
    mentions they don't have an account yet.

    Do NOT use this when: the player already has an API key or is
    asking about game status, upgrades, or ship building. Do NOT use for
    login (MVP uses the same endpoint as register).

    Error expectations: May fail with "username already exists" or network errors.
    If registration fails, advise the player to try a different username.
    """
    client = _get_client()
    try:
        result = await client.register_player(username)
        return _format_result("starfleet_register", result)
    except Exception as e:
        logger.exception("starfleet_register failed")
        return _format_error(
            "starfleet_register",
            e,
            suggestion="Try a different username or check if the server is running.",
        )


@mcp.tool()
async def starfleet_get_base_status() -> str:
    """
    Get the current status of the player's base.

    Use this when: the player asks about their base, resources, buildings,
    fleet, or what they should do next. Also for vague queries like
    "how am I doing" or "what's my status". Use this as the default
    tool when the intent is unclear but relates to the player's state.

    Do NOT use this when: the player explicitly asks to perform an
    action (upgrade, build ships, scan galaxy). Do NOT use for registration.

    Error expectations: Returns 401/403 if API key is missing or invalid. Advise
    the player to register first if they see authentication errors.
    """
    client = _get_client()
    try:
        result = await client.get_base_status()
        return _format_result("starfleet_get_base_status", result)
    except Exception as e:
        logger.exception("starfleet_get_base_status failed")
        return _format_error(
            "starfleet_get_base_status",
            e,
            suggestion="Register first with starfleet_register or check server status.",
        )


@mcp.tool()
async def starfleet_upgrade_building(
    building_type: Annotated[
        Literal[
            "metal_mine",
            "crystal_mine",
            "deuterium_synthesizer",
            "shipyard",
            "research_lab",
        ],
        Field(description="Type of building to upgrade"),
    ],
) -> str:
    """
    Upgrade a building to the next level.

    Use this when: the player explicitly asks to upgrade a specific
    building. Examples: "upgrade metal mine", "upgrade shipyard".

    Do NOT use this when: the player asks about ship upgrades
    (ships cannot be upgraded, only built). Do NOT use when the player
    asks about status or resources without an upgrade intent. Do NOT use
    for fleet upgrades.

    Error expectations: May fail with "insufficient_resources" (show current vs
    needed), "building already upgrading" (wait for completion), or
    "invalid building type". May also fail with auth errors if not registered.
    """
    client = _get_client()
    try:
        result = await client.upgrade_building(building_type)
        return _format_result("starfleet_upgrade_building", result)
    except Exception as e:
        logger.exception("starfleet_upgrade_building failed")
        return _format_error(
            "starfleet_upgrade_building",
            e,
            suggestion=(
                "Check resources with starfleet_get_base_status or wait for "
                "current upgrade."
            ),
        )


@mcp.tool()
async def starfleet_build_ships(
    ship_type: Annotated[
        Literal["fighter", "cruiser"],
        Field(description="Type of ship to build"),
    ],
    quantity: Annotated[int, Field(description="Number of ships to build")],
) -> str:
    """
    Build ships at the shipyard.

    Use this when: the player explicitly asks to build ships.
    Examples: "build 5 fighters", "build ships".

    Do NOT use this when: the player asks to "upgrade ships"
    (ships cannot be upgraded in MVP). Do NOT use for status queries.
    Do NOT use when the player asks about fleet movement or attacks.

    Error expectations: May fail with "insufficient_resources", "invalid ship type",
    or "quantity must be at least 1". Auth errors if not registered.
    Shipyard level may affect build capabilities in future versions.
    """
    client = _get_client()
    try:
        result = await client.build_ships(ship_type, quantity)
        return _format_result("starfleet_build_ships", result)
    except Exception as e:
        logger.exception("starfleet_build_ships failed")
        return _format_error(
            "starfleet_build_ships",
            e,
            suggestion="Check resources with starfleet_get_base_status or verify ship type.",
        )


@mcp.tool()
async def starfleet_get_starmap(
    range: Annotated[int, Field(default=10, description="Scan radius in parsecs")] = 10,
) -> str:
    """
    Scan the galaxy for nearby systems.

    Use this when: the player asks to scan, explore, or view the galaxy.
    Examples: "scan galaxy", "show starmap".
    Use default range (10) unless player specifies otherwise.

    Do NOT use this when: for base status queries. Do NOT use when the
    player asks about their own resources or buildings. Do NOT use for
    fleet dispatch or attack commands (not supported in MVP).

    Error expectations: May return empty results if no systems are in range.
    Auth errors if not registered. Range is capped by server limits.
    """
    client = _get_client()
    try:
        result = await client.get_starmap(range)
        return _format_result("starfleet_get_starmap", result)
    except Exception as e:
        logger.exception("starfleet_get_starmap failed")
        return _format_error(
            "starfleet_get_starmap",
            e,
            suggestion="Ensure the game server is running.",
        )


def main() -> None:
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
