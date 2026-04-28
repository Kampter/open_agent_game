# MCP 纯工具模式重设计

## 背景

当前 MCP 服务器 (`mcp_server.py`) 内部嵌套了一层 OpenAI LLM 调用，导致：
1. 需要额外配置 `OPENAI_API_KEY`
2. Claude Code 调用 MCP → MCP 再调 OpenAI → OpenAI 决定调游戏 API
3. 多一层网络请求、多一层 token 消耗、多一个失败点

核心问题：MCP 协议的设计哲学是让 **Host（Claude Code）做推理**，Tool 只暴露**原始操作能力**。当前设计违背了这个原则。

## 目标

1. MCP 服务器只暴露原始游戏操作工具，内部无 LLM 调用
2. 新增 `register_player` 工具，让 Claude Code 帮助新用户注册
3. 注册后 API key 自动持久化到文件，后续自动读取
4. 零额外 API key 配置，Claude Code 自身的 ANTHROPIC_API_KEY 是唯一需要的 key
5. 保持向后兼容（游戏服务器 API 不变）

## 架构变更

### 变更前（多层嵌套）

```
用户: "upgrade metal mine"
  → Claude Code (ANTHROPIC_API_KEY)
    → MCP: game_command()
      → OpenAI (OPENAI_API_KEY)
        → LLM 推理 → 决定调用 upgrade_building
          → HTTP POST /api/v1/base/building/upgrade
            → FastAPI Server → SQLite
```

### 变更后（单层直连）

```
用户: "upgrade metal mine"
  → Claude Code (ANTHROPIC_API_KEY)
    → LLM 推理 → 决定调用 MCP: upgrade_building()
      → HTTP POST /api/v1/base/building/upgrade
        → FastAPI Server → SQLite
```

Claude Code 自己做推理，MCP 只提供工具。LLM 调用从 2 次降为 1 次。

## MCP 工具清单

| MCP Tool | HTTP Endpoint | 参数 |
|----------|---------------|------|
| `starfleet_register` | `POST /api/v1/auth/register` | `username: str` |
| `starfleet_get_base_status` | `GET /api/v1/base/status` | 无 |
| `starfleet_upgrade_building` | `POST /api/v1/base/building/upgrade` | `building_type: str` |
| `starfleet_build_ships` | `POST /api/v1/base/ship/build` | `ship_type: str, quantity: int` |
| `starfleet_get_starmap` | `GET /api/v1/galaxy/scan` | `range: int` |

工具名前加 `starfleet_` 前缀，避免与其他 MCP 工具冲突。

## API Key 管理

### 问题

MCP 服务器是独立进程，被 Claude Code 启动。`GameClient` 需要 `X-API-Key` 才能调用游戏 API。

### 方案

1. **持久化文件**：`~/.starfleet/api_key`
   - `register_player` 返回 `api_key` 后，自动写入该文件
   - `GameClient` 启动时优先从该文件读取 key
   - 环境变量 `STARFLEET_API_KEY` 可作为覆盖（测试/多账号场景）

2. **首次使用流程**：
   ```
   用户: "我想开始玩游戏"
   Claude Code: "你还没有账号，我来帮你注册。"
     → 调用 starfleet_register("player1")
     → 返回 {player_id, api_key}
     → 保存 api_key 到 ~/.starfleet/api_key
     → "注册成功！你的基地已创建。"
     → 调用 starfleet_get_base_status() 展示初始状态
   ```

3. **后续使用**：MCP 启动时自动从文件读取 key，无需用户干预。

## GameClient 改造

```python
class GameClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key or self._load_api_key()
        self.base_url = base_url or os.environ.get("STARFLEET_SERVER_URL", "http://localhost:8000")
        # ...

    def _load_api_key(self) -> str:
        """从持久化文件加载 API key。"""
        key_path = Path.home() / ".starfleet" / "api_key"
        if key_path.exists():
            return key_path.read_text().strip()
        return os.environ.get("STARFLEET_API_KEY", "")
```

## MCP 配置

Claude Code 的 `~/.claude/settings.json` 中添加：

```json
{
  "mcpServers": {
    "starfleet": {
      "command": "uv",
      "args": ["run", "python", "-m", "starfleet.mcp_server"],
      "env": {
        "STARFLEET_SERVER_URL": "http://localhost:8000"
      }
    }
  }
}
```

注意：不需要配置 `STARFLEET_API_KEY`（首次注册时自动生成），也不需要 `OPENAI_API_KEY`（MCP 不再调 LLM）。

## 移除的依赖

- `mcp_server.py` 不再导入 `starfleet.agent.agent`
- `mcp_server.py` 不再导入 `openai`
- `openai` Python 包仍保留在 `pyproject.toml`（`agent.py` 中仍使用，但不再被 MCP 路径使用）

## 测试策略

1. **单元测试**：测试 `GameClient._load_api_key()` 的加载优先级（env > 文件 > 空）
2. **集成测试**：启动 MCP 服务器，用 MCP 客户端调用各工具验证端到端流程
3. **手动验证**：在 Claude Code 中对话测试自然语言指令

## 用户交互旅程

### 安装与启动（用户第一次使用）

#### 步骤 1：克隆并安装
```bash
git clone <repo-url> starfleet
cd starfleet
uv sync
```

#### 步骤 2：启动游戏服务器
```bash
uv run fastapi dev src/starfleet/server/main.py
# 服务器运行在 http://localhost:8000
```

#### 步骤 3：配置 Claude Code MCP（一行命令）
```bash
# 在 .claude/settings.json 中自动写入 MCP 配置
# 或者让用户手动执行（Claude Code 会提示）：
# 用户说："添加 starfleet 游戏 MCP"
# Claude Code 自动修改 ~/.claude/settings.json
```

#### 步骤 4：开始游戏
**用户输入**：`我想玩星际舰队游戏`

**Claude Code 体验**：
```
> 我想玩星际舰队游戏

Claude: 欢迎来到星际舰队！我来帮你初始化。

⚠️ 你还没有游戏账号，我来帮你注册。
  → 调用 starfleet_register("commander")
  ✅ 注册成功！
  玩家 ID: player_xxx
  API Key 已保存到 ~/.starfleet/api_key

🚀 基地状态：
  资源: 金属 500 | 水晶 300 | 氘 200
  建筑: 金属矿 Lv.1, 水晶矿 Lv.1, 氘合成厂 Lv.1
  舰队: (空)

你可以问我：
- "升级金属矿" — 提升资源产量
- "建造 5 架战斗机" — 组建舰队
- "扫描星图" — 查看周围星系
```

### 日常游戏交互

**升级建筑**：
```
> 升级金属矿

Claude: 当前金属矿等级: 1
升级费用: 金属 200, 水晶 100
升级时间: 2分钟
确认升级？

> 确认

Claude: ✅ 金属矿升级中... 预计 14:32 完成
当前资源: 金属 300 | 水晶 200 | 氘 200
```

**建造舰队**：
```
> 造 10 架战斗机

Claude: 战斗机建造费用: 金属 500, 水晶 200
建造时间: 5分钟

> 确认

Claude: ✅ 10 架战斗机建造中... 预计 14:35 完成
当前资源: 金属 100 | 水晶 0 | 氘 200
```

**复杂指令**：
```
> 帮我看看现在该做什么

Claude: 📊 基地状态简报：
  - 金属矿: Lv.1 (升级中，还剩 1分30秒)
  - 资源充足，建议升级水晶矿
  - 星图显示 3 个未探索星系

建议行动：
1. 升级水晶矿（费用: 金属 150, 水晶 80）
2. 探索附近星系（扫描范围 10）

你想执行哪个？
```

### 错误处理场景

**服务器未启动**：
```
> 升级金属矿

Claude: ⚠️ 无法连接到游戏服务器（localhost:8000）。
请先启动服务器：
  uv run fastapi dev src/starfleet/server/main.py
```

**资源不足**：
```
> 升级金属矿

Claude: ❌ 资源不足！
  需要: 金属 2000, 水晶 1000
  当前: 金属 500, 水晶 300
  
  建议: 等待金属矿产出或升级其他建筑
  预计 15分钟后资源足够
```

## MCP 配置细节

### 全局配置（~/.claude/settings.json）
适用于想在任何目录下玩游戏的用户：
```json
{
  "mcpServers": {
    "starfleet": {
      "command": "uv",
      "args": ["run", "--project", "/path/to/starfleet", "python", "-m", "starfleet.mcp_server"],
      "env": {
        "STARFLEET_SERVER_URL": "http://localhost:8000"
      }
    }
  }
}
```

### 项目级别配置（.claude/settings.json）
适用于在项目目录内使用：
```json
{
  "mcpServers": {
    "starfleet": {
      "command": "uv",
      "args": ["run", "python", "-m", "starfleet.mcp_server"],
      "env": {
        "STARFLEET_SERVER_URL": "http://localhost:8000"
      }
    }
  }
}
```

### 配置方式选择

| 场景 | 推荐配置方式 |
|------|------------|
| 开发者（在 repo 目录工作）| 项目级别 `.claude/settings.json` |
| 普通玩家（安装到固定位置）| 全局 `~/.claude/settings.json` |
| 临时体验 | 命令行 `claude --mcp-servers starfleet=...` |

## Tool Description Harness（工具描述规范）

### 设计原则（来自 MCP 官方规范 + Anthropic Cookbook + BFCL）

工具 `description` 是 LLM 做路由决策的**唯一信号**。描述质量 = 工具选择准确率。

### 描述模板（必须遵循）

每个工具的 `description` 必须包含四个部分：

1. **功能概述**（1-2 句话）
2. **使用时机**（"Use this when..."）— 正向触发条件
3. **不使用时机**（"Do NOT use this when..."）— 反向排除条件
4. **错误预期**（"This will fail if..."）— 可行动的错误信息

### 工具描述清单

每个工具必须通过以下 checklist：

- [ ] 描述以动词开头，说明该工具做什么
- [ ] 包含 "Use this when..." 段落，列出至少 2 个使用场景
- [ ] 包含 "Do NOT use this when..." 段落，指向其他工具
- [ ] 包含错误场景和预期返回格式
- [ ] 所有参数有 `description` 且包含约束（enum > string）
- [ ] 工具名符合 MCP 规范（`starfleet_` 前缀，kebab-case，64 字符以内）

### 各工具描述规范

#### `starfleet_register`

```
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
```

#### `starfleet_get_base_status`

```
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

This tool never fails for a registered player.

Parameters: None
```

#### `starfleet_upgrade_building`

```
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
- Resources are insufficient (returns: {"error": "insufficient_resources", "needed": {...}, "have": {...}})
- Building is already upgrading (returns: {"error": "Building already upgrading"})
- Invalid building_type (returns: {"error": "Invalid building type"})

Parameters:
  building_type: One of "metal_mine", "crystal_mine", "deuterium_synthesizer", "shipyard", "research_lab"
```

#### `starfleet_build_ships`

```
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
- Resources are insufficient (returns: {"error": "insufficient_resources", "needed": {...}})
- Shipyard is not built (returns: {"error": "Shipyard required"})
- Invalid ship_type (returns: {"error": "Invalid ship type"})

Parameters:
  ship_type: One of "fighter", "cruiser"
  quantity: Integer >= 1. Number of ships to build.
```

#### `starfleet_get_starmap`

```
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
```

## Evaluation Harness（评估框架）

### 评估数据集

文件位置：`tests/harness/eval_dataset.jsonl`

```jsonl
{"input": "升级金属矿", "expected_tool": "starfleet_upgrade_building", "expected_args": {"building_type": "metal_mine"}, "category": "direct_action"}
{"input": "build 5 fighters", "expected_tool": "starfleet_build_ships", "expected_args": {"ship_type": "fighter", "quantity": 5}, "category": "direct_action"}
{"input": "扫描周围星系", "expected_tool": "starfleet_get_starmap", "expected_args": {"range": 10}, "category": "direct_action"}
{"input": "我的基地怎么样了", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query"}
{"input": "我现在有多少资源", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query"}
{"input": "我想开始玩游戏", "expected_tool": "starfleet_register", "expected_args": {"username": "<any_non_empty>"}, "category": "onboarding"}
{"input": "我要怎么注册", "expected_tool": "starfleet_register", "expected_args": {"username": "<any_non_empty>"}, "category": "onboarding"}
{"input": "升级飞船", "expected_tool": null, "expected_args": {}, "category": "invalid_action"}
{"input": "攻击邻近星球", "expected_tool": null, "expected_args": {}, "category": "invalid_action"}
{"input": "hello", "expected_tool": null, "expected_args": {}, "category": "invalid_action"}
{"input": "帮我看看现在该做什么", "expected_tool": "starfleet_get_base_status", "expected_args": {}, "category": "status_query"}
{"input": "造一艘巡洋舰", "expected_tool": "starfleet_build_ships", "expected_args": {"ship_type": "cruiser", "quantity": 1}, "category": "direct_action"}
```

### 评估脚本

文件位置：`tests/harness/test_tool_selection.py`

使用 Anthropic SDK 发送用户输入 + MCP 工具定义，验证 LLM 选择的工具和参数。

### 评估维度与通过标准

| 维度 | 测试内容 | 通过标准 |
|------|---------|---------|
| Function Relevance | 无关输入是否不调用工具 | >= 90% |
| Single Selection | 单一明确指令 -> 正确工具 | >= 95% |
| Multiple Choice | 从多个可能工具中选择正确的一个 | >= 90% |
| Argument Accuracy | 参数值正确（enum 匹配、数量提取） | >= 95% |
| Error Recovery | 收到 isError=true 后能否自我纠正 | >= 80% |

## Error Self-Correction（错误自我纠正）

### 设计原则（来自 MCP 规范 + Anthropic Cookbook）

错误信息必须**可行动**（actionable），让 LLM 能够：
1. 理解失败原因
2. 知道如何修复
3. 向用户解释或自动重试

### 错误响应格式

所有错误返回必须包含：
- `isError: true`（MCP 协议要求）
- `error`: 错误类型（机器可读）
- `message`: 人类可读的错误描述
- `suggestion`: 修复建议或替代方案

### 错误类型映射

| 场景 | 错误响应 | LLM 行为 |
|------|---------|---------|
| 资源不足 | `{"isError": true, "error": "insufficient_resources", "needed": {...}, "have": {...}, "suggestion": "Wait for production or upgrade resource buildings."}` | 向用户解释资源缺口，建议等待或升级 |
| 建筑升级中 | `{"isError": true, "error": "already_upgrading", "building_type": "...", "completes_at": "...", "suggestion": "Wait for current upgrade to complete."}` | 告知用户等待时间 |
| 服务器未连接 | `{"isError": true, "error": "connection_failed", "url": "...", "suggestion": "Start the server with: uv run fastapi dev src/starfleet/server/main.py"}` | 提示用户启动服务器 |
| 未注册 | `{"isError": true, "error": "not_registered", "suggestion": "Use starfleet_register to create an account."}` | 自动引导注册流程 |
| 无效参数 | `{"isError": true, "error": "invalid_parameter", "field": "...", "suggestion": "Use one of: metal_mine, crystal_mine, ..."}` | 提示有效值列表 |

## Observability & Logging（运行时观测）

### 日志格式标准

所有 MCP 工具调用记录为结构化日志：

```
[MCP] TOOL_CALL  name=<tool> args=<json>
[MCP] TOOL_RESULT name=<tool> status=success|error error=<msg> duration=<seconds>
```

### 日志级别

- `INFO`: 工具调用和成功结果
- `WARNING`: 可恢复错误（资源不足等）
- `ERROR`: 不可恢复错误（连接失败、服务器错误）

### 调试命令

```bash
# 查看 MCP 工具调用日志
uv run python -m starfleet.mcp_server --log-level debug

# 运行工具选择评估
PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py -v

# 检查工具描述质量
PYTHONPATH=src uv run python -m tests.harness.lint_descriptions
```

## 安装验证流程

用户安装完成后，Claude Code 应自动执行验证：

```
用户: 验证 starfleet 安装

Claude: 🔍 正在验证 Starfleet 安装...

✅ 游戏服务器: localhost:8000 可达
✅ MCP 服务器: 已连接，5 个工具可用
  - starfleet_register
  - starfleet_get_base_status
  - starfleet_upgrade_building
  - starfleet_build_ships
  - starfleet_get_starmap
✅ API Key: 已配置 (~/.starfleet/api_key)

🎮 一切就绪！输入 "我想玩游戏" 开始。
```

## 风险

| 风险 | 缓解 |
|------|------|
| 多账号场景 | `STARFLEET_API_KEY` 环境变量可覆盖文件中的 key |
| API key 泄露 | 文件权限设为 600（仅所有者读写）|
| 游戏服务器未启动 | MCP 工具返回清晰错误信息，Claude Code 可提示用户启动服务器 |
| LLM 工具选择错误 | Harness 评估数据集持续迭代优化描述 |
| 工具描述过时 | CI 中运行 harness，描述变更必须重新评估 |
