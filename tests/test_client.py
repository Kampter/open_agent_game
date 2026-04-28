"""Tests for GameClient API key management and execute routing."""

import os
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from starfleet.client.game_client import GameClient


class TestLoadApiKey:
    """Test API key loading priority."""

    def test_env_var_takes_priority(self):
        """STARFLEET_API_KEY env var overrides file."""
        with (
            patch.dict(os.environ, {"STARFLEET_API_KEY": "env_key"}),
            patch.object(Path, "exists", return_value=True),
            patch.object(Path, "read_text", return_value="file_key"),
        ):
            client = GameClient()
            assert client.api_key == "env_key"

    def test_file_used_when_no_env(self, tmp_path, monkeypatch):
        """Read API key from ~/.starfleet/api_key when env not set."""
        key_file = tmp_path / "api_key"
        key_file.write_text("file_key_123")

        with (
            patch.object(GameClient, "_get_key_path", return_value=key_file),
            patch.dict(os.environ, {}, clear=True),
        ):
            client = GameClient()
            assert client.api_key == "file_key_123"

    def test_empty_when_nothing_available(self):
        """API key is empty string when no source available."""
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(Path, "exists", return_value=False),
        ):
            client = GameClient()
            assert client.api_key == ""


class TestSaveApiKey:
    """Test API key saving to file."""

    def test_save_creates_file_with_correct_permissions(self, tmp_path, monkeypatch):
        """Saving API key creates file with correct content and permissions."""
        key_file = tmp_path / "api_key"

        with patch.object(GameClient, "_get_key_path", return_value=key_file):
            GameClient.save_api_key("sk_test_12345")

        assert key_file.read_text() == "sk_test_12345"
        assert key_file.stat().st_mode & 0o777 == 0o600

    def test_save_overwrites_existing(self, tmp_path, monkeypatch):
        """Saving overwrites existing file."""
        key_file = tmp_path / "api_key"
        key_file.write_text("old_key")

        with patch.object(GameClient, "_get_key_path", return_value=key_file):
            GameClient.save_api_key("sk_new_key")

        assert key_file.read_text() == "sk_new_key"

    def test_save_creates_parent_directory(self, tmp_path, monkeypatch):
        """Saving creates parent dirs if missing."""
        key_file = tmp_path / "starfleet" / "api_key"

        with patch.object(GameClient, "_get_key_path", return_value=key_file):
            GameClient.save_api_key("sk_test")

        assert key_file.exists()


class TestExecuteRouting:
    """Test GameClient.execute() dispatches to the correct internal method."""

    @pytest.mark.asyncio
    async def test_execute_register_player_delegates(self):
        """execute('register_player') calls register_player with username."""
        client = GameClient(api_key="test_key")
        client.register_player = AsyncMock(return_value={"player_id": "p1", "api_key": "sk_1"})

        result = await client.execute("register_player", {"username": "alice"})

        client.register_player.assert_awaited_once_with("alice")
        assert result["player_id"] == "p1"

    @pytest.mark.asyncio
    async def test_execute_get_base_status_delegates(self):
        """execute('get_base_status') calls get_base_status."""
        client = GameClient(api_key="test_key")
        client.get_base_status = AsyncMock(return_value={"name": "Base1"})

        result = await client.execute("get_base_status", {})

        client.get_base_status.assert_awaited_once()
        assert result["name"] == "Base1"

    @pytest.mark.asyncio
    async def test_execute_upgrade_building_delegates(self):
        """execute('upgrade_building') calls upgrade_building with building_type."""
        client = GameClient(api_key="test_key")
        client.upgrade_building = AsyncMock(return_value={"status": "queued"})

        result = await client.execute("upgrade_building", {"building_type": "metal_mine"})

        client.upgrade_building.assert_awaited_once_with("metal_mine")
        assert result["status"] == "queued"

    @pytest.mark.asyncio
    async def test_execute_build_ships_delegates(self):
        """execute('build_ships') calls build_ships with ship_type and quantity."""
        client = GameClient(api_key="test_key")
        client.build_ships = AsyncMock(return_value={"status": "queued"})

        result = await client.execute("build_ships", {"ship_type": "fighter", "quantity": 5})

        client.build_ships.assert_awaited_once_with("fighter", 5)
        assert result["status"] == "queued"

    @pytest.mark.asyncio
    async def test_execute_get_starmap_delegates(self):
        """execute('get_starmap') calls get_starmap with range."""
        client = GameClient(api_key="test_key")
        client.get_starmap = AsyncMock(return_value={"systems": []})

        result = await client.execute("get_starmap", {"range": 20})

        client.get_starmap.assert_awaited_once_with(20)
        assert result["systems"] == []

    @pytest.mark.asyncio
    async def test_execute_get_starmap_defaults_range(self):
        """execute('get_starmap') uses default range=10 when not provided."""
        client = GameClient(api_key="test_key")
        client.get_starmap = AsyncMock(return_value={"systems": []})

        await client.execute("get_starmap", {})

        client.get_starmap.assert_awaited_once_with(10)

    @pytest.mark.asyncio
    async def test_execute_unknown_tool_returns_error(self):
        """execute with unknown tool_name returns an error dict."""
        client = GameClient(api_key="test_key")

        result = await client.execute("unknown_tool", {})

        assert result["error"] == "Unknown tool: unknown_tool"
