"""Tests for GameClient API key management."""

import os
from pathlib import Path
from unittest.mock import patch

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

    def test_save_creates_file_with_correct_permissions(
        self, tmp_path, monkeypatch
    ):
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
