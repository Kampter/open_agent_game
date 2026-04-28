# MVP Spec — "能玩的游戏"

**Goal:** 用户可以通过 `/game` 命令用自然语言与游戏交互，完成最基本的建造和状态查看。验证核心假设：用户是否愿意用自然语言玩 SLG？

**Time Estimate:** 2-3 weeks

**Core Question:** 用户是否愿意用自然语言玩 SLG？

---

## 1. 架构（收敛后）

```
用户 (Claude Code / Codex / 其他 MCP 客户端)
  │
  └── /game: build metal mine to level 3
       │
       ▼
  ┌─────────────────────────────────────┐
  │  MCP Server (mcp server dev)        │
  │  - 暴露 4 个 tools                  │
  │  - 解析 /game 前缀                  │
  └─────────────────────────────────────┘
       │
       ▼
  ┌─────────────────────────────────────┐
  │  Starfleet Agent (single)           │
  │  - OpenAI API (gpt-4o-mini)         │
  │  - Function Calling                 │
  │  - Static Soul (prompt text)        │
  │  - Static Preferences (JSON file)   │
  └─────────────────────────────────────┘
       │
       ▼
  ┌─────────────────────────────────────┐
  │  GameClient (httpx)                 │
  │  - X-API-Key header                 │
  │  - HTTPS                            │
  └─────────────────────────────────────┘
       │
       ▼
  ┌─────────────────────────────────────┐
  │  Game Server (FastAPI)              │
  │  - SQLite (file-based)              │
  │  - In-memory event queue            │
  │  - Tick scheduler (asyncio)         │
  │  - Zero-trust validation            │
  └─────────────────────────────────────┘
```

**关键决策：**
- 单 Agent，直接用 OpenAI API function calling，不用 CrewAI
- SQLite 文件数据库，零运维
- 内存事件队列，不用 Redis
- API Key only，不用 Ed25519 签名
- 文本星图，不用 Three.js

---

## 2. 功能清单

### 2.1 必须实现（MVP）

- [ ] **用户注册/登录** — 首次使用时创建账号，获取 API Key
- [ ] **基地状态查看** — `/game: status` 显示资源、建筑、舰队
- [ ] **建筑升级** — `/game: upgrade metal mine` 扣除资源、加入队列
- [ ] **飞船建造** — `/game: build 5 fighters` 扣除资源、加入队列
- [ ] **建筑/建造完成事件** — 到达时间后自动完成，通知用户
- [ ] **资源产量计算** — 每秒 tick 更新资源（基于建筑等级）
- [ ] **文本星图** — `/game: starmap` 显示周围星系（文本表格）
- [ ] **Human-in-Loop（基础版）** — 所有攻击/出征操作需要用户确认

### 2.2 明确不做（MVP）

- [ ] 多 Agent（Economy/Military 拆分）
- [ ] CrewAI 框架
- [ ] MongoDB / Redis
- [ ] Ed25519 签名验证
- [ ] SSE 事件流（用轮询代替）
- [ ] Three.js 星图
- [ ] Telemetry Agent（只有文本日志）
- [ ] Soul 自学习（静态 prompt）
- [ ] Memory 系统（只有简单 preferences.json）
- [ ] 联盟系统
- [ ] PvP 战斗
- [ ] 科技研发
- [ ] 舰队自动出征

---

## 3. 数据模型

### 3.1 SQLite 表结构

```sql
-- 玩家
CREATE TABLE players (
    player_id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    api_key_hash TEXT NOT NULL,  -- bcrypt hash
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 基地
CREATE TABLE bases (
    base_id TEXT PRIMARY KEY,
    player_id TEXT NOT NULL REFERENCES players(player_id),
    name TEXT DEFAULT 'Main Base',
    pos_x INTEGER DEFAULT 0,
    pos_y INTEGER DEFAULT 0,
    pos_z INTEGER DEFAULT 0,
    metal REAL DEFAULT 500.0,
    crystal REAL DEFAULT 300.0,
    deuterium REAL DEFAULT 100.0,
    energy REAL DEFAULT 0.0,
    metal_rate REAL DEFAULT 30.0,   -- per hour
    crystal_rate REAL DEFAULT 20.0,
    deuterium_rate REAL DEFAULT 10.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 建筑
CREATE TABLE buildings (
    building_id TEXT PRIMARY KEY,
    base_id TEXT NOT NULL REFERENCES bases(base_id),
    building_type TEXT NOT NULL,  -- 'metal_mine', 'crystal_mine', 'shipyard', 'research_lab'
    level INTEGER DEFAULT 0,
    upgrade_end_time TIMESTAMP,   -- NULL if not upgrading
    UNIQUE(base_id, building_type)
);

-- 建造队列
CREATE TABLE build_queue (
    queue_id TEXT PRIMARY KEY,
    base_id TEXT NOT NULL REFERENCES bases(base_id),
    item_type TEXT NOT NULL,      -- 'building' or 'ship'
    item_name TEXT NOT NULL,      -- 'metal_mine' or 'fighter'
    target_level INTEGER,         -- for buildings
    quantity INTEGER,             -- for ships
    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    end_time TIMESTAMP NOT NULL,
    completed BOOLEAN DEFAULT FALSE
);

-- 舰队
CREATE TABLE fleets (
    fleet_id TEXT PRIMARY KEY,
    player_id TEXT NOT NULL REFERENCES players(player_id),
    base_id TEXT NOT NULL REFERENCES bases(base_id),
    name TEXT DEFAULT 'Fleet',
    status TEXT DEFAULT 'docked', -- 'docked', 'moving', 'returning'
    mission TEXT,                 -- 'attack', 'scout', 'transport'
    dest_x INTEGER,
    dest_y INTEGER,
    dest_z INTEGER,
    departure_time TIMESTAMP,
    arrival_time TIMESTAMP
);

-- 舰队中的飞船
CREATE TABLE fleet_ships (
    fleet_id TEXT NOT NULL REFERENCES fleets(fleet_id),
    ship_type TEXT NOT NULL,      -- 'fighter', 'cruiser', 'battleship'
    quantity INTEGER NOT NULL,
    PRIMARY KEY(fleet_id, ship_type)
);

-- 星图
CREATE TABLE galaxy (
    system_id TEXT PRIMARY KEY,
    pos_x INTEGER NOT NULL,
    pos_y INTEGER NOT NULL,
    pos_z INTEGER NOT NULL,
    name TEXT,
    owner_id TEXT REFERENCES players(player_id),
    resource_metal REAL DEFAULT 0,
    resource_crystal REAL DEFAULT 0,
    resource_deuterium REAL DEFAULT 0,
    UNIQUE(pos_x, pos_y, pos_z)
);

-- 操作日志（最简单的审计）
CREATE TABLE audit_logs (
    log_id TEXT PRIMARY KEY,
    player_id TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 3.2 建筑配置（代码中硬编码）

```python
BUILDING_CONFIG = {
    "metal_mine": {
        "name": "Metal Mine",
        "base_cost": {"metal": 60, "crystal": 15},
        "cost_multiplier": 1.5,
        "base_rate": 30,  # metal per hour at level 1
        "rate_increment": 15,
        "build_time_minutes": 2,  # MVP: short for testing
    },
    "crystal_mine": {
        "name": "Crystal Mine",
        "base_cost": {"metal": 48, "crystal": 24},
        "cost_multiplier": 1.6,
        "base_rate": 20,
        "rate_increment": 10,
        "build_time_minutes": 3,
    },
    "deuterium_synthesizer": {
        "name": "Deuterium Synthesizer",
        "base_cost": {"metal": 225, "crystal": 75},
        "cost_multiplier": 1.5,
        "base_rate": 10,
        "rate_increment": 5,
        "build_time_minutes": 5,
    },
    "shipyard": {
        "name": "Shipyard",
        "base_cost": {"metal": 400, "crystal": 200},
        "cost_multiplier": 2.0,
        "base_rate": 0,  # no resource production
        "rate_increment": 0,
        "build_time_minutes": 10,
    },
    "research_lab": {
        "name": "Research Lab",
        "base_cost": {"metal": 200, "crystal": 400},
        "cost_multiplier": 2.0,
        "base_rate": 0,
        "rate_increment": 0,
        "build_time_minutes": 15,
    },
}

SHIP_CONFIG = {
    "fighter": {
        "name": "Fighter",
        "cost": {"metal": 3000, "crystal": 1000},
        "build_time_minutes": 5,
        "attack": 50,
        "defense": 10,
        "speed": 12500,
        "cargo": 50,
    },
    "cruiser": {
        "name": "Cruiser",
        "cost": {"metal": 20000, "crystal": 7000, "deuterium": 2000},
        "build_time_minutes": 20,
        "attack": 400,
        "defense": 100,
        "speed": 15000,
        "cargo": 800,
    },
}
```

---

## 4. API 设计

### 4.1 认证

```
POST /api/v1/auth/register
  Body: {"username": "string"}
  Response: {"player_id": "...", "api_key": "sk_...", "message": "Save this API key!"}

POST /api/v1/auth/login
  Body: {"username": "string"}
  Response: {"player_id": "...", "api_key": "sk_..."}
```

所有其他请求需要 Header: `X-API-Key: sk_...`

### 4.2 基地操作

```
GET /api/v1/base/status
  Response: {
    "base_id": "...",
    "name": "Main Base",
    "position": [0, 0, 0],
    "resources": {"metal": 1200, "crystal": 800, "deuterium": 300},
    "resource_rates": {"metal": 45, "crystal": 30, "deuterium": 15},
    "buildings": {
      "metal_mine": {"level": 2, "upgrading": false},
      "crystal_mine": {"level": 1, "upgrading": true, "completes_at": "..."}
    },
    "build_queue": [
      {"item": "fighter", "quantity": 5, "completes_at": "..."}
    ],
    "fleet": {"docked": {"fighter": 10, "cruiser": 2}}
  }

POST /api/v1/base/building/upgrade
  Body: {"building_type": "metal_mine"}
  Response: {"status": "queued", "completes_at": "...", "cost": {...}}
  Error: {"error": "insufficient_resources", "needed": {...}, "have": {...}}

POST /api/v1/base/ship/build
  Body: {"ship_type": "fighter", "quantity": 5}
  Response: {"status": "queued", "completes_at": "...", "cost": {...}}
```

### 4.3 舰队操作

```
GET /api/v1/fleet/list
  Response: [{"fleet_id": "...", "name": "Fleet 1", "status": "docked", "ships": {...}}]

POST /api/v1/fleet/dispatch
  Body: {
    "fleet_id": "...",
    "target": [10, 20, 5],
    "mission": "attack" | "scout" | "transport"
  }
  Response: {"status": "dispatched", "arrives_at": "..."}
  
POST /api/v1/fleet/recall
  Body: {"fleet_id": "..."}
  Response: {"status": "recalled", "arrives_at": "..."}
```

### 4.4 星图

```
GET /api/v1/galaxy/scan?range=10
  Response: {
    "systems": [
      {"position": [0, 0, 0], "name": "Your Base", "owner": "you"},
      {"position": [5, 3, 1], "name": "System A", "owner": null},
      {"position": [-2, 8, 4], "name": "System B", "owner": "player_xxx"}
    ]
  }
```

### 4.5 事件（轮询）

```
GET /api/v1/events?since=iso_timestamp
  Response: {
    "events": [
      {"type": "build_complete", "item": "metal_mine", "level": 3, "at": "..."},
      {"type": "ship_complete", "item": "fighter", "quantity": 5, "at": "..."}
    ]
  }
```

---

## 5. Agent 设计

### 5.1 Agent Prompt（Static Soul）

```
You are the Starfleet Commander, an AI assistant that helps the player manage their space empire.

Your personality: Professional, concise, efficient. You speak like a military advisor.

Your capabilities:
- Check base status and resources
- Upgrade buildings (metal mine, crystal mine, deuterium synthesizer, shipyard, research lab)
- Build ships (fighter, cruiser)
- View the starmap
- Dispatch fleets for attack, scout, or transport missions

Rules:
- ALWAYS check if the player has enough resources before suggesting an upgrade
- ALWAYS confirm with the player before dispatching fleets (especially attacks)
- Report completion times clearly
- Use military terminology for flavor but keep information clear

When suggesting actions, format as:
1. Current situation brief
2. Proposed action with resource cost
3. Expected outcome / completion time
4. Ask for confirmation if needed
```

### 5.2 Tools（Function Calling）

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_base_status",
            "description": "Get the current status of the player's base including resources, buildings, and fleet",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "upgrade_building",
            "description": "Upgrade a building to the next level. Costs resources and takes time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "building_type": {
                        "type": "string",
                        "enum": ["metal_mine", "crystal_mine", "deuterium_synthesizer", "shipyard", "research_lab"],
                        "description": "The type of building to upgrade"
                    }
                },
                "required": ["building_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "build_ships",
            "description": "Build ships at the shipyard. Costs resources and takes time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ship_type": {
                        "type": "string",
                        "enum": ["fighter", "cruiser"],
                        "description": "The type of ship to build"
                    },
                    "quantity": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "Number of ships to build"
                    }
                },
                "required": ["ship_type", "quantity"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_starmap",
            "description": "Get a text representation of the nearby galaxy systems",
            "parameters": {
                "type": "object",
                "properties": {
                    "range": {
                        "type": "integer",
                        "default": 10,
                        "description": "Scan range in parsecs"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "dispatch_fleet",
            "description": "Dispatch a fleet to a target system. REQUIRES PLAYER CONFIRMATION for attacks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "fleet_id": {"type": "string"},
                    "target": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Target coordinates [x, y, z]"
                    },
                    "mission": {
                        "type": "string",
                        "enum": ["attack", "scout", "transport"],
                        "description": "Mission type"
                    }
                },
                "required": ["fleet_id", "target", "mission"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_events",
            "description": "Get recent events (building completions, fleet arrivals, etc.)",
            "parameters": {
                "type": "object",
                "properties": {
                    "since": {
                        "type": "string",
                        "description": "ISO timestamp to get events since"
                    }
                }
            }
        }
    }
]
```

### 5.3 Human-in-Loop（基础版）

```python
CONFIRMATION_REQUIRED = {"attack", "fleet_dispatch"}  # 这些操作需要确认

async def handle_tool_call(tool_call):
    if tool_call.name in CONFIRMATION_REQUIRED:
        # 生成确认卡片
        return {
            "requires_confirmation": True,
            "action": tool_call.name,
            "details": format_action_details(tool_call),
            "prompt": "Confirm this action? [Y/n]"
        }
    else:
        # 直接执行
        return await execute_tool(tool_call)
```

---

## 6. 游戏循环（Tick Scheduler）

```python
async def game_tick():
    """Run every second"""
    now = datetime.utcnow()
    
    # 1. 资源产量更新
    await update_resource_production()
    
    # 2. 检查建造队列
    completed_builds = await check_build_queue(now)
    for build in completed_builds:
        await complete_building(build)
        await notify_player(build.player_id, f"{build.item_name} completed!")
    
    # 3. 检查飞船建造
    completed_ships = await check_ship_queue(now)
    for ship in completed_ships:
        await add_ships_to_base(ship)
        await notify_player(ship.player_id, f"{ship.quantity} {ship.ship_type}(s) built!")
    
    # 4. 检查舰队到达
    arrived_fleets = await check_fleet_arrivals(now)
    for fleet in arrived_fleets:
        await handle_fleet_arrival(fleet)
```

---

## 7. MCP Server Tools

```python
@mcp.tool()
async def game_command(command: str) -> str:
    """
    Execute a game command using natural language.
    Examples: "upgrade metal mine", "build 5 fighters", "show my base status"
    """
    # 1. 调用 Starfleet Agent with the command
    # 2. Agent decides which tools to call
    # 3. Handle confirmations if needed
    # 4. Return formatted response

@mcp.tool()
async def game_status() -> str:
    """Get a quick summary of base status"""

@mcp.tool()
async def game_events() -> str:
    """Get recent events and notifications"""
```

---

## 8. 项目结构

```
starfleet/
├── pyproject.toml
├── README.md
├── src/
│   └── starfleet/
│       ├── __init__.py
│       ├── agent/
│       │   ├── __init__.py
│       │   ├── agent.py          # Single agent (OpenAI function calling)
│       │   ├── soul.py           # Static soul/prompt
│       │   └── tools.py          # Tool definitions
│       ├── client/
│       │   ├── __init__.py
│       │   └── game_client.py    # HTTP client to game server
│       ├── server/
│       │   ├── __init__.py
│       │   ├── main.py           # FastAPI app
│       │   ├── auth.py           # Registration/login
│       │   ├── base.py           # Base operations
│       │   ├── fleet.py          # Fleet operations
│       │   ├── galaxy.py         # Galaxy/starmap
│       │   ├── tick.py           # Game tick scheduler
│       │   └── db.py             # SQLite connection
│       └── mcp_server.py         # MCP server entry point
├── tests/
│   ├── test_server/
│   │   ├── test_auth.py
│   │   ├── test_base.py
│   │   └── test_tick.py
│   └── test_agent/
│       └── test_tools.py
└── scripts/
    └── init_galaxy.py            # Generate initial galaxy systems
```

---

## 9. Definition of Done

- [ ] 用户可以注册并获取 API Key
- [ ] 用户可以通过 `/game: status` 查看基地状态
- [ ] 用户可以通过 `/game: upgrade metal mine` 升级建筑
- [ ] 用户可以通过 `/game: build 5 fighters` 建造飞船
- [ ] 建筑/飞船在建造时间到达后自动完成并通知用户
- [ ] 资源每秒自动增长
- [ ] 用户可以通过 `/game: starmap` 查看周围星系
- [ ] 所有攻击/出征操作需要用户确认
- [ ] 单元测试覆盖率 ≥ 80%
- [ ] ruff + mypy 通过
- [ ] 代码在 feature worktree 中开发，合并到 main

---

## 10. 技术栈

| 组件 | 技术 | 理由 |
|------|------|------|
| Python 包管理 | uv | 用户指定 |
| Agent LLM | OpenAI API (gpt-4o-mini) | 便宜、快、function calling 成熟 |
| Agent 框架 | 无（直接用 API） | Anthropic: "avoid complex frameworks" |
| HTTP Client | httpx | 现代、async |
| Server | FastAPI | 现代、async、自动文档 |
| Database | SQLite | 零运维，文件型，MVP 够用 |
| Event Queue | 内存 asyncio Queue | 无需外部依赖 |
| Tick | asyncio.create_task | 简单定时循环 |
| MCP Server | mcp Python SDK | 官方 SDK |
| 测试 | pytest + pytest-asyncio | 标准 |
| Lint | ruff | 快、全功能 |
| 类型 | mypy | 标准 |
