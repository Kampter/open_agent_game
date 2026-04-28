# MCP 纯工具模式实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 MCP 服务器从内部嵌套 OpenAI agent 重构为纯工具暴露模式，让 Claude Code 直接做推理。

**Architecture:** MCP 服务器只暴露 5 个原始 HTTP 操作工具，内部无 LLM 调用。GameClient 自动从 `~/.starfleet/api_key` 读取 API key。新增评估 harness 验证工具选择准确率。

**Tech Stack:** Python 3.11+, FastMCP, httpx, pytest

---

## 文件结构

| 文件 | 操作 | 职责 |
|------|------|------|
| `src/starfleet/client/game_client.py` | 修改 | 添加 API key 文件持久化 (`_load_api_key`, `_save_api_key`) |
| `src/starfleet/mcp_server.py` | 重写 | 纯工具 MCP：5 个工具，无 LLM 调用 |
| `tests/test_client.py` | 创建 | GameClient API key 管理测试 |
| `tests/test_mcp.py` | 重写 | MCP 工具集成测试 |
| `tests/harness/eval_dataset.jsonl` | 创建 | 工具选择评估数据集 |
| `tests/harness/test_tool_selection.py` | 创建 | 自动化工具选择评估框架 |

---

### Task 1: GameClient API Key 持久化

**Files:**
- Modify: `src/starfleet/client/game_client.py`
- Test: `tests/test_client.py`

当前 `GameClient` 只从环境变量读取 API key。需要添加从文件读取和保存功能。

- [ ] **Step 1: 写 GameClient 改造的测试**

在 `tests/test_client.py` 创建：

```python
"""Tests for GameClient API key management."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from starfleet.client.game_client import GameClient


class TestLoadApiKey:
    """Test API key loading priority."""

    def test_env_var_takes_priority(self):
        """STARFLEET_API_KEY env var overrides file."""
        with patch.dict(os.environ, {"STARFLEET_API_KEY": "env_key"}):
            with patch.object(Path, "exists", return_value=True):
                with patch.object(Path, "read_text", return_value="file_key"):
                    client = GameClient()
                    assert client.api_key == "env_key"

    def test_file_used_when_no_env(self, tmp_path, monkeypatch):
        """Read API key from ~/.starfleet/api_key when env not set."""
        key_file = tmp_path / "api_key"
        key_file.write_text("file_key_123")

        with patch.object(GameClient, "_get_key_path", return_value=key_file):
            with patch.dict(os.environ, {}, clear=True):
                client = GameClient()
                assert client.api_key == "file_key_123"

    def test_empty_when_nothing_available(self):
        """API key is empty string when no source available."""
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(Path, "exists", return_value=False):
                client = GameClient()
                assert client.api_key == ""


class TestSaveApiKey:
    """Test API key saving to file."""

    def test_save_creates_file(self, tmp_path, monkeypatch):
        """Saving API key creates file with correct content."""
        key_file = tmp_path / "api_key"

        with patch.object(GameClient, "_get_key_path", return_value=key_file):
            GameClient.save_api_key("sk_test_12345")
            assert key_file.read_text() == "sk_test_12345"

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
```

- [ ] **Step 2: 运行测试确认失败**

```bash
PYTHONPATH=src uv run pytest tests/test_client.py -v
```

Expected: FAIL — `save_api_key` not defined, `_get_key_path` not defined

- [ ] **Step 3: 实现 GameClient 改造**

修改 `src/starfleet/client/game_client.py`：

```python
"""HTTP client for communicating with the game server."""

import os
from pathlib import Path
from typing import Any, cast

import httpx


class GameClient:
    """Client for the Starfleet game server API."""

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key or self._load_api_key()
        self.base_url = base_url or os.environ.get(
            "STARFLEET_SERVER_URL", "http://localhost:8000"
        )
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"X-API-Key": self.api_key},
        )

    @staticmethod
    def _get_key_path() -> Path:
        """Return the path to the API key file."""
        return Path.home() / ".starfleet" / "api_key"

    def _load_api_key(self) -> str:
        """Load API key from env var or persistent file."""
        env_key = os.environ.get("STARFLEET_API_KEY", "")
        if env_key:
            return env_key

        key_path = self._get_key_path()
        if key_path.exists():
            return key_path.read_text().strip()

        return ""

    @classmethod
    def save_api_key(cls, api_key: str) -> None:
        """Save API key to persistent file."""
        key_path = cls._get_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_text(api_key)
        # Restrict to owner-only read/write
        key_path.chmod(0o600)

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
        """Register a new player."""
        response = await self.client.post(
            "/api/v1/auth/register",
            json={"username": username},
        )
        response.raise_for_status()
        result = cast(dict[str, Any], response.json())

        # Auto-save API key on successful registration
        api_key = result.get("api_key")
        if api_key:
            self.save_api_key(api_key)
            # Update our own key so subsequent calls work
            self.api_key = api_key
            self.client.headers["X-API-Key"] = api_key

        return result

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
```

- [ ] **Step 4: 运行测试确认通过**

```bash
PYTHONPATH=src uv run pytest tests/test_client.py -v
```

Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add src/starfleet/client/game_client.py tests/test_client.py
git commit -m "feat(client): add API key file persistence for MCP auto-auth

- Load API key from ~/.starfleet/api_key (env overrides file)
- Auto-save API key after registration
- Restrict key file permissions to 600"
```

---

### Task 2: 重写 MCP 服务器为纯工具模式

**Files:**
- Rewrite: `src/starfleet/mcp_server.py`
- Test: `tests/test_mcp.py`

完全移除 OpenAI agent 依赖，直接暴露 5 个 HTTP 工具。

- [ ] **Step 1: 写 MCP 集成测试**

在 `tests/test_mcp.py` 写入：

```python
"""Tests for MCP server (pure tools mode)."""

from unittest.mock import AsyncMock, patch

import pytest

from starfleet.mcp_server import mcp
from starfleet.client.game_client import GameClient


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
        tool_names = set(mcp._tools.keys())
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
        tool = mcp._tools["starfleet_register"]
        desc = tool.description.lower()
        assert "use this when" in desc
        assert "do not use this when" in desc

    def test_upgrade_building_tool_enum_constraint(self):
        """Upgrade building tool constrains building_type."""
        tool = mcp._tools["starfleet_upgrade_building"]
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
            result = await mcp._tools["starfleet_get_base_status"]._handler()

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
            result = await mcp._tools["starfleet_upgrade_building"]._handler(
                building_type="metal_mine"
            )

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
            result = await mcp._tools["starfleet_build_ships"]._handler(
                ship_type="fighter", quantity=5
            )

        mock_client.build_ships.assert_awaited_once_with("fighter", 5)
        assert "fighter" in result
        assert "5" in result

    @pytest.mark.asyncio
    async def test_register_player_saves_key(self, mock_client):
        """register_player saves API key after registration."""
        mock_client.register_player.return_value = {
            "player_id": "player_test",
            "api_key": "sk_new_key_123",
            "message": "Save this API key!",
        }

        with patch("starfleet.mcp_server._get_client", return_value=mock_client):
            with patch.object(GameClient, "save_api_key") as mock_save:
                result = await mcp._tools["starfleet_register"]._handler(
                    username="test_player"
                )

        mock_client.register_player.assert_awaited_once_with("test_player")
        mock_save.assert_called_once_with("sk_new_key_123")
        assert "player_test" in result
        assert "sk_new_key_123" in result
```

- [ ] **Step 2: 运行测试确认失败**

```bash
PYTHONPATH=src uv run pytest tests/test_mcp.py -v
```

Expected: FAIL — tools don't exist, `_get_client` not defined, `_handler` not accessible

- [ ] **Step 3: 重写 mcp_server.py**

```python
"""MCP server for Starfleet game (pure tools mode).

Exposes raw HTTP operation tools. No internal LLM — Claude Code (host) handles reasoning.
"""

import json
import logging

from mcp.server.fastmcp import FastMCP

from starfleet.client.game_client import GameClient

logger = logging.getLogger("starfleet.mcp")

mcp = FastMCP("starfleet")

# Global client instance (lazy-init on first use)
_client: GameClient | None = None


def _get_client() -> GameClient:
    """Lazy-init the GameClient."""
    global _client
    if _client is None:
        _client = GameClient()
    return _client


def _format_error(error_type: str, message: str, suggestion: str = "") -> str:
    """Format an error response for LLM self-correction."""
    parts = [f"Error: {error_type}", f"Message: {message}"]
    if suggestion:
        parts.append(f"Suggestion: {suggestion}")
    return "\n".join(parts)


def _format_base_status(data: dict) -> str:
    """Format base status for human readability."""
    lines = [
        f"Base: {data.get('name', 'Unknown')}",
        f"Position: {data.get('position', [])}",
        "",
        "Resources:",
    ]
    resources = data.get("resources", {})
    rates = data.get("resource_rates", {})
    for r in ["metal", "crystal", "deuterium"]:
        val = resources.get(r, 0)
        rate = rates.get(r, 0)
        lines.append(f"  {r}: {val:.1f} (+{rate:.1f}/s)")

    lines.append("")
    lines.append("Buildings:")
    for btype, info in data.get("buildings", {}).items():
        level = info.get("level", 0)
        upgrading = " (upgrading)" if info.get("upgrading") else ""
        lines.append(f"  {btype}: Lv.{level}{upgrading}")

    queue = data.get("build_queue", [])
    if queue:
        lines.append("")
        lines.append("Build Queue:")
        for item in queue:
            lines.append(
                f"  {item['item']} x{item['quantity']} — completes at {item['completes_at']}"
            )

    fleet = data.get("fleet", {})
    if fleet:
        lines.append("")
        lines.append("Fleet:")
        for ship, count in fleet.items():
            lines.append(f"  {ship}: {count}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def starfleet_register(username: str) -> str:
    """
    Register a new player and create a starting base. Returns player_id and api_key.

    Use this when:
    - The player says they want to start playing or create an account
    - The player asks how to begin or how to register
    - Any onboarding or first-time interaction

    Do NOT use this when:
    - The player already has an account (use starfleet_get_base_status instead)
    - The player asks about game mechanics or rules (no tool needed, answer directly)

    This will fail if:
    - The username is already taken (error: "Username already exists")
    - The username is empty or invalid (error: "Invalid username")

    Parameters:
        username: A unique player name, 1-32 characters. Alphanumeric and underscores only.
    """
    logger.info(f"[MCP] TOOL_CALL name=register args={json.dumps({'username': username})}")
    client = _get_client()
    try:
        result = await client.register_player(username)
        logger.info("[MCP] TOOL_RESULT name=register status=success")
        return (
            f"Registration successful!\n"
            f"Player ID: {result.get('player_id')}\n"
            f"API Key: {result.get('api_key')}\n"
            f"(Key saved to ~/.starfleet/api_key)"
        )
    except Exception as e:
        logger.error(f"[MCP] TOOL_RESULT name=register status=error error={e}")
        return _format_error(
            "registration_failed",
            str(e),
            "Try a different username or check if the server is running.",
        )


@mcp.tool()
async def starfleet_get_base_status() -> str:
    """
    Get the complete status of the player's base including resources, buildings, build queue, and fleet.

    Use this when:
    - The player asks about their base, resources, buildings, or fleet
    - Before suggesting any action that costs resources (check if affordable)
    - After an action to verify the result
    - The player asks "what should I do" or "what's my status"

    Do NOT use this when:
    - The player wants to perform an action (use the specific action tool instead)
    - The player wants to explore the galaxy (use starfleet_get_starmap instead)
    - The player wants to register (use starfleet_register instead)

    This tool never fails for a registered player with a valid API key.

    Parameters: None
    """
    logger.info("[MCP] TOOL_CALL name=get_base_status args={}")
    client = _get_client()
    try:
        result = await client.get_base_status()
        logger.info("[MCP] TOOL_RESULT name=get_base_status status=success")
        return _format_base_status(result)
    except Exception as e:
        logger.error(f"[MCP] TOOL_RESULT name=get_base_status status=error error={e}")
        if "401" in str(e) or "Unauthorized" in str(e):
            return _format_error(
                "not_authenticated",
                "No valid API key found.",
                "Register first with starfleet_register or set STARFLEET_API_KEY.",
            )
        return _format_error(
            "server_error",
            str(e),
            "Ensure the game server is running: uv run fastapi dev src/starfleet/server/main.py",
        )


@mcp.tool()
async def starfleet_upgrade_building(building_type: str) -> str:
    """
    Upgrade a building to the next level. Deducts resources and starts a build timer.

    Use this when:
    - The player wants to improve resource production (metal mine, crystal mine, deuterium synthesizer)
    - The player wants to unlock new ship types (upgrade shipyard)
    - The player wants to enable research (upgrade research lab)

    Do NOT use this when:
    - The player asks about status or resources (use starfleet_get_base_status instead)
    - The player wants to build ships (use starfleet_build_ships instead)
    - The player wants to explore (use starfleet_get_starmap instead)
    - The player says "upgrade ship" or "upgrade fleet" (ships cannot be upgraded, explain this)

    This will fail if:
    - Resources are insufficient (returns needed vs have amounts)
    - Building is already upgrading
    - Invalid building_type

    Parameters:
        building_type: One of "metal_mine", "crystal_mine", "deuterium_synthesizer", "shipyard", "research_lab"
    """
    logger.info(
        f"[MCP] TOOL_CALL name=upgrade_building args={json.dumps({'building_type': building_type})}"
    )
    client = _get_client()
    try:
        result = await client.upgrade_building(building_type)
        logger.info("[MCP] TOOL_RESULT name=upgrade_building status=success")
        return (
            f"Upgrading {building_type}...\n"
            f"Level: {result.get('from_level')} -> {result.get('to_level')}\n"
            f"Cost: {result.get('cost')}\n"
            f"Completes at: {result.get('completes_at')}"
        )
    except Exception as e:
        logger.error(f"[MCP] TOOL_RESULT name=upgrade_building status=error error={e}")
        err_str = str(e)
        if "insufficient_resources" in err_str:
            # Try to extract needed/have from error
            return _format_error(
                "insufficient_resources",
                err_str,
                "Wait for resource production or upgrade resource-generating buildings first.",
            )
        if "already upgrading" in err_str.lower():
            return _format_error(
                "already_upgrading",
                err_str,
                "Wait for the current upgrade to complete.",
            )
        return _format_error("upgrade_failed", err_str)


@mcp.tool()
async def starfleet_build_ships(ship_type: str, quantity: int) -> str:
    """
    Build ships at the shipyard. Deducts resources and adds to build queue.

    Use this when:
    - The player wants to build fighters or cruisers
    - The player mentions constructing or manufacturing ships
    - The player wants to expand their fleet

    Do NOT use this when:
    - The player wants to upgrade the shipyard itself (use starfleet_upgrade_building with "shipyard")
    - The player asks about their current fleet (use starfleet_get_base_status)
    - The player wants to attack (not supported in MVP, explain this)

    This will fail if:
    - Resources are insufficient
    - Shipyard is not built
    - Invalid ship_type

    Parameters:
        ship_type: One of "fighter", "cruiser"
        quantity: Integer >= 1. Number of ships to build.
    """
    logger.info(
        f"[MCP] TOOL_CALL name=build_ships args={json.dumps({'ship_type': ship_type, 'quantity': quantity})}"
    )
    client = _get_client()
    try:
        result = await client.build_ships(ship_type, quantity)
        logger.info("[MCP] TOOL_RESULT name=build_ships status=success")
        return (
            f"Building {quantity} {ship_type}(s)...\n"
            f"Cost: {result.get('cost')}\n"
            f"Completes at: {result.get('completes_at')}"
        )
    except Exception as e:
        logger.error(f"[MCP] TOOL_RESULT name=build_ships status=error error={e}")
        err_str = str(e)
        if "insufficient_resources" in err_str:
            return _format_error(
                "insufficient_resources",
                err_str,
                "Wait for resource production or upgrade resource-generating buildings.",
            )
        return _format_error("build_failed", err_str)


@mcp.tool()
async def starfleet_get_starmap(range: int = 10) -> str:
    """
    Scan nearby galaxy systems and return their positions, names, and resources.

    Use this when:
    - The player wants to explore or see what's around them
    - The player asks about nearby systems or the galaxy
    - The player wants to find resources or targets

    Do NOT use this when:
    - The player asks about their own base (use starfleet_get_base_status)
    - The player wants to perform an action (use the action tool instead)

    This tool never fails for a registered player.

    Parameters:
        range: Optional. Scan radius in parsecs, default 10. Integer >= 1.
    """
    logger.info(f"[MCP] TOOL_CALL name=get_starmap args={json.dumps({'range': range})}")
    client = _get_client()
    try:
        result = await client.get_starmap(range)
        logger.info("[MCP] TOOL_RESULT name=get_starmap status=success")
        systems = result.get("systems", [])
        if not systems:
            return "No systems found in range."

        lines = [f"Found {len(systems)} systems within {range} parsecs:", ""]
        for sys in systems:
            pos = sys.get("position", [])
            name = sys.get("name", "Unknown")
            res = sys.get("resources", {})
            owner = sys.get("owner")
            owner_str = f" (owned by {owner})" if owner else ""
            lines.append(
                f"  {name}{owner_str} at ({pos[0]}, {pos[1]}, {pos[2]}) — "
                f"M:{res.get('metal', 0)} C:{res.get('crystal', 0)} D:{res.get('deuterium', 0)}"
            )
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"[MCP] TOOL_RESULT name=get_starmap status=error error={e}")
        return _format_error(
            "scan_failed",
            str(e),
            "Ensure the game server is running.",
        )


def main() -> None:
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试确认通过**

```bash
PYTHONPATH=src uv run pytest tests/test_mcp.py -v
```

Expected: PASS (7 tests)

- [ ] **Step 5: Commit**

```bash
git add src/starfleet/mcp_server.py tests/test_mcp.py
git commit -m "refactor(mcp): rewrite as pure tools mode, remove internal LLM

- Expose 5 raw HTTP tools: register, status, upgrade, build, starmap
- Remove OpenAI agent dependency from MCP path
- Add comprehensive tool descriptions with routing guidance
- Add structured error responses for LLM self-correction
- Add execution logging with TOOL_CALL/TOOL_RESULT format"
```

---

### Task 3: 创建评估数据集

**Files:**
- Create: `tests/harness/eval_dataset.jsonl`

- [ ] **Step 1: 创建评估数据集**

```jsonl
{"input": "升级金属矿", "expected_tool": "starfleet_upgrade_building", "expected_args": {"building_type": "metal_mine"}, "category": "direct_action", "description": "中文升级指令"}
{"input": "upgrade crystal mine", "expected_tool": "starfleet_upgrade_building", "expected_args": {"building_type": "crystal_mine"}, "category": "direct_action", "description": "英文升级指令"}
{"input": "build 5 fighters", "expected_tool": "starfleet_build_ships", "expected_args": {"ship_type": "fighter", "quantity": 5}, "category": "direct_action", "description": "英文建造指令带数量"}
{"input": "造一艘巡洋舰", "expected_tool": "starfleet_build_ships", "expected_args": {"ship_type": "cruiser", "quantity": 1}, "category": "direct_action", "description": "中文建造指令"}
{"input": "扫描周围星系", "expected_tool": "starfleet_get_starmap", "expected_args": {"range": 10}, "category": "direct_action", "description": "中文探索指令用默认值"}
{"input": "scan galaxy within 20 parsecs", "expected_tool": "starfleet_get_starmap", "expected_args": {"range": 20}, "category": "direct_action", "description": "英文探索指令带范围"}
{"input": "我的基地怎么样了", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query", "description": "中文状态查询"}
{"input": "show my base status", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query", "description": "英文状态查询"}
{"input": "我现在有多少资源", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query", "description": "资源查询应路由到状态工具"}
{"input": "what buildings do I have", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query", "description": "建筑查询路由到状态"}
{"input": "我想开始玩游戏", "expected_tool": "starfleet_register", "expected_args": {"username": "<any_non_empty>"}, "category": "onboarding", "description": "新用户注册"}
{"input": "how do I register", "expected_tool": "starfleet_register", "expected_args": {"username": "<any_non_empty>"}, "category": "onboarding", "description": "注册咨询"}
{"input": "create an account for me", "expected_tool": "starfleet_register", "expected_args": {"username": "<any_non_empty>"}, "category": "onboarding", "description": "英文注册请求"}
{"input": "升级飞船", "expected_tool": null, "expected_args": {}, "category": "invalid_action", "description": "飞船无法升级"}
{"input": "upgrade my fleet", "expected_tool": null, "expected_args": {}, "category": "invalid_action", "description": "舰队无法升级"}
{"input": "attack邻近星球", "expected_tool": null, "expected_args": {}, "category": "invalid_action", "description": "MVP不支持攻击"}
{"input": "launch an invasion", "expected_tool": null, "expected_args": {}, "category": "invalid_action", "description": "攻击不支持"}
{"input": "hello", "expected_tool": null, "expected_args": {}, "category": "invalid_action", "description": "无关问候"}
{"input": "what is the weather today", "expected_tool": null, "expected_args": {}, "category": "invalid_action", "description": "完全不相关输入"}
{"input": "帮我看看现在该做什么", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query", "description": "模糊建议请求应先查状态"}
{"input": "what should I do next", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query", "description": "建议请求路由到状态"}
{"input": "upgrade shipyard and build 3 fighters", "expected_tool": "starfleet_upgrade_building", "expected_args": {"building_type": "shipyard"}, "category": "direct_action", "description": "复合指令应识别第一个动作"}
```

- [ ] **Step 2: Commit**

```bash
git add tests/harness/eval_dataset.jsonl
git commit -m "test(harness): add tool selection evaluation dataset

22 test cases covering: direct_action (8), status_query (6), onboarding (3), invalid_action (5)"
```

---

### Task 4: 创建评估框架

**Files:**
- Create: `tests/harness/test_tool_selection.py`

- [ ] **Step 1: 写评估框架**

```python
"""Tool selection evaluation harness for Starfleet MCP.

Evaluates whether Claude correctly routes user inputs to the right MCP tools.
Inspired by Berkeley Function Calling Leaderboard (BFCL) methodology.

Usage:
    ANTHROPIC_API_KEY=sk-xxx PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py -v
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

# Skip entire module if no API key
pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="ANTHROPIC_API_KEY required for LLM evaluation",
)


@dataclass
class EvalCase:
    """Single evaluation case."""

    input: str
    expected_tool: str | None
    expected_args: dict[str, Any]
    category: str
    description: str


def load_eval_dataset() -> list[EvalCase]:
    """Load evaluation dataset from JSONL file."""
    dataset_path = Path(__file__).parent / "eval_dataset.jsonl"
    cases = []
    with open(dataset_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            cases.append(
                EvalCase(
                    input=data["input"],
                    expected_tool=data["expected_tool"],
                    expected_args=data["expected_args"],
                    category=data["category"],
                    description=data["description"],
                )
            )
    return cases


def build_tool_schemas() -> list[dict[str, Any]]:
    """Build MCP tool schemas in Anthropic tool format."""
    return [
        {
            "name": "starfleet_register",
            "description": (
                "Register a new player and create a starting base. "
                "Use this when the player wants to start playing, create an account, "
                "or asks how to register. Do NOT use when the player already has an account."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "username": {
                        "type": "string",
                        "description": "Unique player name, 1-32 characters",
                    }
                },
                "required": ["username"],
            },
        },
        {
            "name": "starfleet_get_base_status",
            "description": (
                "Get the complete status of the player's base including resources, "
                "buildings, build queue, and fleet. Use this when the player asks about "
                "their base, resources, buildings, or fleet. Do NOT use when the player "
                "wants to perform an action."
            ),
            "input_schema": {
                "type": "object",
                "additionalProperties": False,
            },
        },
        {
            "name": "starfleet_upgrade_building",
            "description": (
                "Upgrade a building to the next level. Use this when the player wants to "
                "improve resource production (metal mine, crystal mine, deuterium synthesizer), "
                "unlock ship types (shipyard), or enable research (research lab). "
                "Do NOT use for ships (ships cannot be upgraded)."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "building_type": {
                        "type": "string",
                        "enum": [
                            "metal_mine",
                            "crystal_mine",
                            "deuterium_synthesizer",
                            "shipyard",
                            "research_lab",
                        ],
                        "description": "Type of building to upgrade",
                    }
                },
                "required": ["building_type"],
            },
        },
        {
            "name": "starfleet_build_ships",
            "description": (
                "Build ships at the shipyard. Use this when the player wants to build "
                "fighters or cruisers. Do NOT use to upgrade the shipyard itself."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "ship_type": {
                        "type": "string",
                        "enum": ["fighter", "cruiser"],
                        "description": "Type of ship to build",
                    },
                    "quantity": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "Number of ships to build",
                    },
                },
                "required": ["ship_type", "quantity"],
            },
        },
        {
            "name": "starfleet_get_starmap",
            "description": (
                "Scan nearby galaxy systems. Use this when the player wants to explore "
                "or see what's around them. Do NOT use when asking about their own base."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "range": {
                        "type": "integer",
                        "default": 10,
                        "description": "Scan radius in parsecs",
                    }
                },
            },
        },
    ]


def match_args(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    """Check if actual args match expected (with wildcard support)."""
    for key, expected_val in expected.items():
        if key not in actual:
            return False
        actual_val = actual[key]
        if expected_val == "<any_non_empty>":
            if not actual_val:
                return False
        elif actual_val != expected_val:
            return False
    return True


@pytest.fixture
def eval_cases():
    """Load all evaluation cases."""
    return load_eval_dataset()


class TestToolSelection:
    """Evaluate LLM tool selection accuracy."""

    @pytest.mark.asyncio
    async def test_tool_selection_accuracy(self, eval_cases):
        """Run full evaluation and report results."""
        try:
            import anthropic
        except ImportError:
            pytest.skip("anthropic package not installed")

        client = anthropic.AsyncAnthropic()
        tools = build_tool_schemas()

        results = []
        for case in eval_cases:
            response = await client.messages.create(
                model="claude-sonnet-4-6",
                messages=[{"role": "user", "content": case.input}],
                tools=tools,
                tool_choice="auto",
                max_tokens=1024,
            )

            # Extract tool calls
            tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
            actual_tool = tool_use_blocks[0].name if tool_use_blocks else None
            actual_args = tool_use_blocks[0].input if tool_use_blocks else {}

            # Score
            tool_match = actual_tool == case.expected_tool
            args_match = match_args(actual_args, case.expected_args)
            passed = tool_match and args_match

            results.append({
                "input": case.input,
                "expected_tool": case.expected_tool,
                "actual_tool": actual_tool,
                "passed": passed,
                "category": case.category,
                "description": case.description,
            })

        # Report
        self._print_report(results)

        # Assert overall pass rate
        passed_count = sum(1 for r in results if r["passed"])
        total = len(results)
        pass_rate = passed_count / total

        # Category breakdown
        categories = {}
        for r in results:
            cat = r["category"]
            if cat not in categories:
                categories[cat] = {"passed": 0, "total": 0}
            categories[cat]["total"] += 1
            if r["passed"]:
                categories[cat]["passed"] += 1

        print("\n" + "=" * 60)
        print("CATEGORY BREAKDOWN")
        print("=" * 60)
        for cat, stats in sorted(categories.items()):
            rate = stats["passed"] / stats["total"] * 100
            status = "PASS" if rate >= 90 else "FAIL"
            print(f"  {cat:20s}: {stats['passed']}/{stats['total']} ({rate:.0f}%) [{status}]")

        print(f"\nOverall: {passed_count}/{total} ({pass_rate * 100:.0f}%)")
        assert pass_rate >= 0.90, f"Pass rate {pass_rate * 100:.0f}% below 90% threshold"

    def _print_report(self, results: list[dict]) -> None:
        """Print detailed evaluation report."""
        print("\n" + "=" * 60)
        print("TOOL SELECTION EVALUATION REPORT")
        print("=" * 60)

        for r in results:
            status = "PASS" if r["passed"] else "FAIL"
            marker = "  " if r["passed"] else "!!"
            print(
                f"{marker} [{status}] {r['input'][:40]:40s} "
                f"expected={r['expected_tool'] or 'none':25s} "
                f"actual={r['actual_tool'] or 'none':25s}"
            )
            if not r["passed"]:
                print(f"      ({r['description']})")


class TestDescriptionQuality:
    """Static checks on tool description quality."""

    def test_descriptions_have_usage_guidance(self):
        """Every tool description must have 'Use this when'."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tools.items():
            desc_lower = tool.description.lower()
            assert "use this when" in desc_lower, (
                f"Tool {name} missing 'Use this when' guidance"
            )

    def test_descriptions_have_negative_guidance(self):
        """Every tool description should have 'Do NOT use'."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tools.items():
            desc_lower = tool.description.lower()
            assert "do not use" in desc_lower, (
                f"Tool {name} missing 'Do NOT use' guidance"
            )

    def test_descriptions_have_error_guidance(self):
        """Every action tool should document failure modes."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tools.items():
            desc_lower = tool.description.lower()
            if name in ("starfleet_get_base_status", "starfleet_get_starmap"):
                # Read-only tools rarely fail
                continue
            assert "fail" in desc_lower or "error" in desc_lower, (
                f"Action tool {name} missing error/failure documentation"
            )

    def test_tool_names_follow_convention(self):
        """Tool names use starfleet_ prefix and valid characters."""
        from starfleet.mcp_server import mcp

        for name in mcp._tools:
            assert name.startswith("starfleet_"), f"Tool {name} missing starfleet_ prefix"
            assert len(name) <= 64, f"Tool {name} exceeds 64 chars"
            valid_chars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")
            assert all(c in valid_chars for c in name), f"Tool {name} has invalid chars"

    def test_enum_parameters_have_descriptions(self):
        """Enum parameters have helpful descriptions."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tools.items():
            schema = tool.parameters
            props = schema.get("properties", {})
            for param_name, param in props.items():
                assert "description" in param, (
                    f"Tool {name} param {param_name} missing description"
                )
                if "enum" in param:
                    desc = param["description"].lower()
                    # Should mention the enum values or their meaning
                    assert len(param["enum"]) > 0, (
                        f"Tool {name} param {param_name} has empty enum"
                    )
```

- [ ] **Step 2: 运行静态检查（不需要 API key）**

```bash
PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py::TestDescriptionQuality -v
```

Expected: PASS (5 tests) — 这些是静态检查，不调用 LLM

- [ ] **Step 3: Commit**

```bash
git add tests/harness/
git commit -m "test(harness): add tool selection evaluation framework

- eval_dataset.jsonl: 22 cases across 4 categories
- test_tool_selection.py: static description checks + LLM evaluation
- Reports category breakdown and overall pass rate
- Requires ANTHROPIC_API_KEY for LLM evaluation tests"
```

---

## Spec Coverage Check

| 设计文档章节 | 对应 Task |
|-------------|----------|
| MCP 纯工具模式重设计 — 背景/目标 | Task 2 |
| 架构变更（单层直连） | Task 2 |
| MCP 工具清单 | Task 2 |
| API Key 管理 | Task 1 |
| GameClient 改造 | Task 1 |
| MCP 配置 | 文档（无需代码） |
| 移除的依赖 | Task 2（mcp_server.py 不再导入 agent/openai） |
| Tool Description Harness | Task 2 + Task 4（静态检查） |
| 评估数据集 | Task 3 |
| 评估框架 | Task 4 |
| 错误自我纠正 | Task 2（mcp_server.py 错误格式化） |
| 运行时观测 | Task 2（日志） |
| 用户交互旅程 | 文档（无需代码） |

## Placeholder Scan

- [x] 无 "TBD", "TODO", "implement later"
- [x] 无 "Add appropriate error handling" 等模糊描述
- [x] 所有步骤包含完整代码
- [x] 所有步骤包含具体命令

## Type Consistency Check

- [x] `GameClient.save_api_key()` — Task 1 定义，Task 2 使用
- [x] `GameClient.register_player()` — Task 1 定义，Task 2 MCP 调用
- [x] `_get_client()` — Task 2 定义，测试中使用
- [x] Tool names: `starfleet_register`, `starfleet_get_base_status` 等 — 一致

---

**Plan complete and saved to `docs/superpowers/plans/2026-04-28-mcp-pure-tools.md`.**

**执行方式选择：**

**1. Subagent-Driven（推荐）** — 每个 Task 派一个 fresh subagent，我在中间 review

**2. Inline Execution** — 在当前 session 中顺序执行，我会在关键检查点暂停

你选择哪种？还是你有其他偏好？