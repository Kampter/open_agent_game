"""Tests for MCP server (pure tools mode)."""

from unittest.mock import AsyncMock, patch

import pytest

from starfleet.client.game_client import GameClient
from starfleet.mcp_server import mcp


@pytest.fixture
def mock_client():
    """Create a mock GameClient."""
    client = AsyncMock(spec=GameClient)
    client.api_key = "test_key"
    return client


class TestMcpTools:
    """Test MCP tool definitions."""

    def test_tools_are_registered(self):
        """All expected tools are registered with the MCP server."""
        tool_names = set(mcp._tool_manager._tools.keys())
        expected = {
            "starfleet_register",
            "starfleet_get_base_status",
            "starfleet_upgrade_building",
            "starfleet_build_ships",
            "starfleet_get_starmap",
        }
        assert tool_names == expected, f"Missing tools: {expected - tool_names}"

    def test_register_tool_has_description(self):
        """Register tool has routing guidance in description."""
        tool = mcp._tool_manager._tools["starfleet_register"]
        desc = tool.description.lower()
        assert "use this when" in desc
        assert "do not use this when" in desc

    def test_upgrade_building_tool_enum_constraint(self):
        """Upgrade building tool constrains building_type."""
        tool = mcp._tool_manager._tools["starfleet_upgrade_building"]
        schema = tool.parameters
        props = schema.get("properties", {})
        assert "building_type" in props
        assert "enum" in props["building_type"]
        enum_values = props["building_type"]["enum"]
        assert "metal_mine" in enum_values
        assert "shipyard" in enum_values


class TestMcpToolExecution:
    """Test MCP tool execution with mocked client."""

    @pytest.mark.asyncio
    async def test_get_base_status_returns_formatted(self, mock_client):
        """get_base_status formats server response."""
        mock_client.get_base_status.return_value = {
            "name": "Test Base",
            "resources": {"metal": 500.0, "crystal": 300.0, "deuterium": 100.0},
            "buildings": {"metal_mine": {"level": 1, "upgrading": False}},
            "fleet": {},
            "build_queue": [],
        }

        with patch("starfleet.mcp_server._get_client", return_value=mock_client):
            tool = mcp._tool_manager._tools["starfleet_get_base_status"]
            result = await tool.fn()

        assert "Test Base" in result
        assert "500" in result
        assert "metal_mine" in result

    @pytest.mark.asyncio
    async def test_upgrade_building_delegates_to_client(self, mock_client):
        """upgrade_building delegates to GameClient.upgrade_building."""
        mock_client.upgrade_building.return_value = {
            "status": "queued",
            "building_type": "metal_mine",
            "from_level": 1,
            "to_level": 2,
        }

        with patch("starfleet.mcp_server._get_client", return_value=mock_client):
            tool = mcp._tool_manager._tools["starfleet_upgrade_building"]
            result = await tool.fn(building_type="metal_mine")

        mock_client.upgrade_building.assert_awaited_once_with("metal_mine")
        assert "metal_mine" in result

    @pytest.mark.asyncio
    async def test_build_ships_delegates_to_client(self, mock_client):
        """build_ships delegates to GameClient.build_ships."""
        mock_client.build_ships.return_value = {
            "status": "queued",
            "ship_type": "fighter",
            "quantity": 5,
        }

        with patch("starfleet.mcp_server._get_client", return_value=mock_client):
            tool = mcp._tool_manager._tools["starfleet_build_ships"]
            result = await tool.fn(ship_type="fighter", quantity=5)

        mock_client.build_ships.assert_awaited_once_with("fighter", 5)
        assert "fighter" in result
        assert "5" in result

    @pytest.mark.asyncio
    async def test_register_player_delegates_to_client(self, mock_client):
        """register_player delegates to GameClient.register_player."""
        mock_client.register_player.return_value = {
            "player_id": "player_test",
            "api_key": "sk_new_key_123",
            "message": "Save this API key!",
        }

        with patch("starfleet.mcp_server._get_client", return_value=mock_client):
            tool = mcp._tool_manager._tools["starfleet_register"]
            result = await tool.fn(username="test_player")

        mock_client.register_player.assert_awaited_once_with("test_player")
        assert "player_test" in result
        assert "sk_new_key_123" in result

    @pytest.mark.asyncio
    async def test_get_starmap_delegates_to_client(self, mock_client):
        """get_starmap delegates to GameClient.get_starmap."""
        mock_client.get_starmap.return_value = {
            "systems": [
                {
                    "position": [5, 0, 0],
                    "name": "Alpha Centauri",
                    "owner": None,
                    "resources": {"metal": 5000, "crystal": 3000, "deuterium": 1000},
                }
            ]
        }

        with patch("starfleet.mcp_server._get_client", return_value=mock_client):
            tool = mcp._tool_manager._tools["starfleet_get_starmap"]
            result = await tool.fn(range=10)

        mock_client.get_starmap.assert_awaited_once_with(10)
        assert "Alpha Centauri" in result
        assert "5000" in result
