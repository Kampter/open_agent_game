"""HTTP client for communicating with the game server."""

import os
from pathlib import Path
from typing import Any, cast

import httpx


class GameClient:
    """Client for the Starfleet game server API."""

    @staticmethod
    def _get_key_path() -> Path:
        """Return the path to the API key file."""
        return Path.home() / ".starfleet" / "api_key"

    @staticmethod
    def _load_api_key() -> str:
        """Load API key from env or file."""
        env_key = os.environ.get("STARFLEET_API_KEY", "")
        if env_key:
            return env_key

        key_path = GameClient._get_key_path()
        if key_path.exists():
            return key_path.read_text().strip()

        return ""

    @classmethod
    def save_api_key(cls, api_key: str) -> None:
        """Save API key to file with restricted permissions."""
        key_path = cls._get_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_text(api_key)
        key_path.chmod(0o600)

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key or self._load_api_key()
        self.base_url = base_url or os.environ.get("STARFLEET_SERVER_URL", "http://localhost:8000")
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"X-API-Key": self.api_key},
        )

    async def get_base_status(self) -> dict[str, Any]:
        """Get base status."""
        response = await self.client.get("/api/v1/base/status")
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def upgrade_building(self, building_type: str) -> dict[str, Any]:
        """Upgrade a building."""
        response = await self.client.post(
            "/api/v1/base/building/upgrade",
            json={"building_type": building_type},
        )
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def build_ships(self, ship_type: str, quantity: int) -> dict[str, Any]:
        """Build ships."""
        response = await self.client.post(
            "/api/v1/base/ship/build",
            json={"ship_type": ship_type, "quantity": quantity},
        )
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def get_starmap(self, range: int = 10) -> dict[str, Any]:
        """Get starmap."""
        response = await self.client.get("/api/v1/galaxy/scan", params={"range": range})
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def register_player(self, username: str) -> dict[str, Any]:
        """Register a new player and persist the API key."""
        response = await self.client.post(
            "/api/v1/auth/register",
            json={"username": username},
        )
        response.raise_for_status()
        data = cast(dict[str, Any], response.json())
        if "api_key" in data:
            self.save_api_key(data["api_key"])
            self.api_key = data["api_key"]
            self.client.headers["X-API-Key"] = data["api_key"]
        return data

    async def execute(self, tool_name: str, params: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool by name. Used by the agent."""
        if tool_name == "get_base_status":
            return await self.get_base_status()
        elif tool_name == "upgrade_building":
            return await self.upgrade_building(params["building_type"])
        elif tool_name == "build_ships":
            return await self.build_ships(params["ship_type"], params["quantity"])
        elif tool_name == "get_starmap":
            return await self.get_starmap(params.get("range", 10))
        elif tool_name == "register_player":
            return await self.register_player(params["username"])
        else:
            return {"error": f"Unknown tool: {tool_name}"}
