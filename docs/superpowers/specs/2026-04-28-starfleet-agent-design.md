# Starfleet SLG Game Agent System — Design Specification

**Date:** 2026-04-28  
**Version:** 1.0  
**Status:** Approved

---

## 1. 设计目标

构建一个可嵌入 AI 编程工具（Claude Code、Codex 等）的星际 SLG 游戏 Agent 系统。用户通过 `/game` 命令以自然语言与游戏交互，Agent 自动化执行基地运营、资源采集、舰队出征等任务，并在关键决策节点引入 Human-in-Loop。

长期目标是演化为**通用 Agent 编排框架**——SLG 只是第一个领域插件，未来可扩展到 RPG、模拟经营等场景。

---

## 2. 系统架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                         用户层 (AI工具内)                            │
│                    MCP Server / Skill.md                             │
│         暴露：/game:* 指令  +  事件通知  +  /star 可视化             │
└──────────────────────────────────────────────────────────────────────┘
                                │
┌───────────────────────────────┴─────────────────────────────────────┐
│                      Agent 编排框架 (通用层)                          │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐     │
│  │                CrewOrchestrator                             │     │
│  │  - 任务路由 (intent → 目标 agent)                           │     │
│  │  - 自主级别控制 (autonomy_level: strict/nominal/full)       │     │
│  │  - Human-in-Loop 决策拦截                                   │     │
│  │  - 事件订阅分发 (server_events → 目标 agent)                │     │
│  │  - 报告生成与调度                                           │     │
│  │  - Agent 生命周期管理 (注册/启动/停止)                      │     │
│  └────────────────────────────────────────────────────────────┘     │
│                                                                      │
│  ┌──────────────────────────┐  ┌──────────────────────────────┐    │
│  │    Agent Registry        │  │    Autonomy Engine           │    │
│  │  (动态注册/发现 agent)    │  │  (决策：自动执行 or 确认)    │    │
│  └──────────────────────────┘  └──────────────────────────────┘    │
│                                                                      │
│  ┌──────────────────────────┐  ┌──────────────────────────────┐    │
│  │    Event Dispatcher      │  │    Report Scheduler          │    │
│  │  (server→agent 事件路由)  │  │  (定期/触发式 状态报告)      │    │
│  └──────────────────────────┘  └──────────────────────────────┘    │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐     │
│  │           Security Module (认证 + 反作弊)                   │     │
│  │  - 请求签名验证                                             │     │
│  │  - 操作审计日志                                             │     │
│  │  - 速率限制与异常检测                                       │     │
│  └────────────────────────────────────────────────────────────┘     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │      领域插件接口        │
                    │  (IAgentRole, ISkill,  │
                    │   IGameState, IEvent)  │
                    └───────────┬───────────┘
                                │
┌───────────────────────────────┴─────────────────────────────────────┐
│                      SLG 领域插件 (具体实现)                          │
│                                                                      │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────────┐  │
│  │ Commander  │ │  Economy   │ │  Military  │ │   Diplomatic   │  │
│  │  Agent     │ │  Agent     │ │  Agent     │ │    Agent       │  │
│  │ (决策中枢)  │ │ (资源管理)  │ │ (战斗指挥)  │ │  (联盟/外交)   │  │
│  └────────────┘ └────────────┘ └────────────┘ └────────────────┘  │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐     │
│  │              SLG Skills / Tools                             │     │
│  │  - build_structure()    - send_fleet()   - research_tech() │     │
│  │  - gather_resource()    - scout()        - form_alliance() │     │
│  │  - upgrade_base()       - attack()       - trade()         │     │
│  └────────────────────────────────────────────────────────────┘     │
└─────────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │   A2A 网关 (MVP+预留)  │
                    │  跨玩家 Agent 通信     │
                    └───────────────────────┘
                                │
┌───────────────────────────────┴─────────────────────────────────────┐
│                      游戏服务器层 (FastAPI + MongoDB + Redis)         │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐     │
│  │              Security Layer                                 │     │
│  │  - API Key 认证                                             │     │
│  │  - Agent 签名验证                                           │     │
│  │  - 请求时间戳 + 防重放                                      │     │
│  │  - 操作审计日志                                             │     │
│  │  - 速率限制                                                 │     │
│  │  - 服务器端权威状态计算 (零信任客户端)                      │     │
│  └────────────────────────────────────────────────────────────┘     │
│                                                                      │
│  ┌─────────────────────────┐  ┌──────────────────────────────┐     │
│  │    Game API (FastAPI)   │  │    Event Bus (Redis)         │     │
│  │  - /api/v1/base/*       │  │  - pub/sub 频道              │     │
│  │  - /api/v1/fleet/*      │  │  - 事件持久化队列             │     │
│  │  - /api/v1/combat/*     │  │  - 离线玩家事件积压           │     │
│  │  - /api/v1/galaxy/*     │  │  - SSE 桥接                   │     │
│  │  - /api/v1/tech/*       │  │                              │     │
│  │  - /api/v1/auth/*       │  │                              │     │
│  └─────────────────────────┘  └──────────────────────────────┘     │
│                                                                      │
│  ┌─────────────────────────┐  ┌──────────────────────────────┐     │
│  │    Game Engine          │  │    Tick Scheduler            │     │
│  │  - 资源产量计算          │  │  - 建筑完成事件              │     │
│  │  - 战斗结算引擎          │  │  - 战斗遭遇检测              │     │
│  │  - 移动碰撞检测          │  │  - 侦察报告生成              │     │
│  │  - 科技效果应用          │  │  - 周期性世界更新            │     │
│  │  - 反作弊验证            │  │                              │     │
│  └─────────────────────────┘  └──────────────────────────────┘     │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              Data Layer (MongoDB)                             │   │
│  │  Players · Bases · Fleets · Battles · Galaxy · TechTree      │   │
│  │  AuditLogs · SecurityTokens · RateLimitCounters              │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. 开发流程与工作流

### 3.1 项目管理工具链

| 工具 | 用途 |
|------|------|
| **uv** | Python 依赖管理、虚拟环境、脚本运行 |
| **git** | 版本控制 |
| **git worktree** | 每个功能在独立工作树中开发，隔离变更 |
| **pytest** | TDD 测试框架 |
| **ruff** | 代码格式化和 lint |

### 3.2 分支与工作流策略

```
main                    (稳定分支，只接受通过 review 的合并)
  │
  ├── feature/scaffold  (worktree: scaffold)  → 合并后删除
  │
  ├── feature/auth      (worktree: auth)      → 合并后删除
  │
  ├── feature/base      (worktree: base)      → 合并后删除
  │
  └── feature/combat    (worktree: combat)    → 合并后删除
```

**工作流：**
1. 从 `main` 创建 feature branch
2. 用 `git worktree add` 在独立目录中开发
3. 该功能的所有开发、测试、调试在 worktree 中完成
4. 通过 review 后，合并回 `main`，删除 worktree

### 3.3 TDD 开发规范

**每个功能必须遵循红-绿-重构循环：**

```
1. 写测试（红）         → 测试失败，确认测试有效
2. 写最小实现（绿）     → 测试通过
3. 重构（保持绿）       → 优化代码，测试仍通过
4. 提交                 → 一个逻辑变更一个 commit
```

**测试分层：**

| 层级 | 范围 | 工具 | 速度 |
|------|------|------|------|
| 单元测试 | 单个函数/类 | pytest + mock | <1s |
| 集成测试 | 模块间交互 | pytest + test DB | <10s |
| E2E 测试 | 完整 API 流程 | pytest + httpx | <30s |

**测试要求：**
- 所有业务逻辑必须有单元测试覆盖
- 所有 API 端点必须有集成测试
- 使用 `pytest-asyncio` 处理异步代码
- 外部依赖（MongoDB、Redis）使用 mock 或 fakeredis/mongomock

### 3.4 功能边界与完成标准

**每个功能（feature）必须有明确的 Definition of Done：**

```
✅ 实现代码已编写并通过所有测试
✅ 单元测试覆盖率 ≥ 80%
✅ 集成测试覆盖主要流程
✅ 代码通过 ruff 检查（无 warning）
✅ 类型注解完整（mypy 通过）
✅ 文档字符串覆盖公共 API
✅ worktree 中的变更已 review 并合并到 main
```

### 3.5 代码质量护栏

```toml
# pyproject.toml 中的 ruff 配置
[tool.ruff]
line-length = 100
target-version = "py311"
select = ["E", "F", "I", "N", "W", "UP", "B", "C4", "SIM"]

[tool.ruff.lint.pydocstyle]
convention = "google"

# pytest 配置
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
addopts = "--strict-markers -v"
```

---

## 4. 核心组件职责

| 组件 | 职责 | MVP 范围 |
|------|------|----------|
| MCP Server | 暴露游戏 tools 给 AI 工具，解析 `/game` 指令 | 必须 |
| Commander Agent | 路由用户意图，决定自主/确认模式，生成报告 | 必须 |
| Economy Agent | 管理资源、建筑队列、生产优化 | 必须 |
| Military Agent | 舰队调度、出征计划、战斗策略 | 必须 |
| Diplomatic Agent | 联盟管理、A2A 外交通信 | MVP+ |
| Security Module | 请求签名、操作审计、速率限制、反作弊 | 必须 |
| Event Bus (Redis) | 服务器→Agent 事件推送，离线事件缓存 | 必须 |
| Game Engine | 资源计算、战斗结算、移动模拟、反作弊验证 | 必须 |
| Tick Scheduler | 定时触发世界更新事件 | 必须 |
| Web Dashboard | Three.js 星图可视化 (`/star`) | MVP 简化版 |

---

## 5. 数据模型

### 4.1 通用框架层模型（领域无关）

```python
class AgentRole:
    role_id: str          # "commander", "economy", "military"...
    name: str
    autonomy_level: str   # "strict" | "nominal" | "full"
    skills: List[Skill]
    subscriptions: List[str]  # 订阅的事件类型

class Task:
    task_id: str
    agent_role: str
    skill_name: str
    parameters: dict
    status: str           # "pending" | "running" | "completed" | "failed"
    created_at: datetime
    completed_at: datetime | None
    result: dict | None
    requires_confirmation: bool

class GameEvent:
    event_id: str
    event_type: str       # 领域定义，如 "build_complete", "attack_detected"
    player_id: str
    timestamp: datetime
    payload: dict
    urgency: str          # "info" | "warning" | "critical"

class AutonomyRule:
    rule_id: str
    condition: str        # 条件表达式
    action: str           # "auto_execute" | "ask_confirmation" | "report_only"
    agent_role: str
```

### 4.2 SLG 领域模型（MongoDB 集合）

```python
# 玩家
class Player:
    player_id: str
    username: str
    api_key_hash: str           # API Key 哈希（不存储明文）
    agent_public_key: str       # Agent 实例的公钥（用于验证签名）
    created_at: datetime
    last_login: datetime
    alliance_id: str | None

# API Token（用于短期认证）
class ApiToken:
    token_id: str
    player_id: str
    token_hash: str
    created_at: datetime
    expires_at: datetime
    last_used: datetime
    revoked: bool

# 操作审计日志
class AuditLog:
    log_id: str
    player_id: str
    action: str                 # "build", "fleet_dispatch", "attack"...
    parameters: dict
    server_state_before: dict   # 操作前的服务器状态快照
    server_state_after: dict    # 操作后的服务器状态快照
    timestamp: datetime
    ip_address: str | None
    signature_valid: bool       # Agent 签名是否验证通过

# 基地
class Base:
    base_id: str
    player_id: str
    name: str
    position: Coordinate        # {x, y, z} 星系坐标
    buildings: dict             # {building_type: {level, upgrade_end_time}}
    resources: Resources        # {metal, crystal, deuterium, energy}
    resource_rates: Resources   # 每小时产量
    fleet: dict                 # {ship_type: count}
    defenses: dict              # {defense_type: count}
    build_queue: List[BuildTask]
    research_queue: List[ResearchTask]

# 舰队
class Fleet:
    fleet_id: str
    player_id: str
    base_id: str                # 出发基地
    ships: dict                 # {ship_type: count}
    status: str                 # "orbiting" | "moving" | "attacking" | "returning"
    current_position: Coordinate
    target_position: Coordinate | None
    target_base_id: str | None
    departure_time: datetime | None
    arrival_time: datetime | None
    mission: str                # "attack" | "transport" | "colonize" | "scout"

# 战斗
class Battle:
    battle_id: str
    attacker_fleet_id: str
    defender_base_id: str
    start_time: datetime
    end_time: datetime | None
    status: str                 # "ongoing" | "completed"
    rounds: List[BattleRound]
    result: BattleResult | None

# 星图
class Galaxy:
    system_id: str
    position: Coordinate
    celestial_body: str         # "planet" | "asteroid" | "nebula"
    owner_id: str | None
    resource_richness: dict
```

---

## 6. 安全与反作弊设计

### 5.1 核心原则：服务器零信任

**所有游戏状态变更的计算和验证必须在服务器端完成。** Agent 客户端只负责：
1. 提交**意图**（"我要升级金属矿"）
2. 携带认证信息证明身份
3. 接收服务器计算结果

**服务器不信任客户端的任何状态声明。** 例如：
- 客户端不能声明"我有 10000 金属"——服务器只相信自己数据库里的资源值
- 客户端不能加速建造——服务器只按数据库里的 `upgrade_end_time` 判断
- 客户端不能伪造战斗结果——战斗结算完全在服务器端执行

### 5.2 认证机制

**第一层：玩家身份认证（API Key）**

```
1. 用户首次使用 /game 时，Agent 引导用户完成注册/登录
2. 服务器返回 API Key（格式: sk_starfleet_{随机32字符}）
3. Agent 将 API Key 安全存储在本地（~/.starfleet/credentials）
4. 所有 HTTP 请求携带 Header: X-API-Key: sk_starfleet_xxx
5. 服务器验证 API Key 哈希，确认玩家身份
```

**第二层：Agent 实例认证（签名验证）**

```
1. Agent 首次运行时，生成 Ed25519 密钥对
2. 公钥注册到服务器（与 player_id 绑定）
3. 私钥安全存储在本地（不可导出）
4. 每次发送指令时，Agent 用私钥对请求签名
   签名内容: method + path + body + timestamp + nonce
5. 服务器用公钥验证签名，确保请求来自绑定的 Agent 实例
```

**签名流程：**
```
Agent 端:
  timestamp = now_unix_ms()
  nonce = random_uuid()
  payload = f"POST|/api/v1/base/building/upgrade|{json_body}|{timestamp}|{nonce}"
  signature = ed25519_sign(private_key, payload)
  
  Headers:
    X-API-Key: sk_starfleet_xxx
    X-Agent-Signature: base64(signature)
    X-Timestamp: timestamp
    X-Nonce: nonce

服务器端:
  1. 验证 API Key → 获取 player_id 和 agent_public_key
  2. 验证 timestamp 在合理范围（±5分钟）
  3. 验证 nonce 未被使用过（Redis 存储，5分钟过期）
  4. 用 agent_public_key 验证签名
  5. 全部通过才执行请求
```

**第三层：短期 Token（SSE 连接）**

```
SSE 长连接使用短期 Token:
  1. Agent 先用 API Key + 签名换取临时 Token（15分钟有效）
  2. SSE 连接使用 Token 认证
  3. Token 过期前自动刷新
  4. Token 绑定到具体连接，不可复用
```

### 5.3 反作弊验证

**操作前验证：**

| 操作类型 | 服务器验证内容 |
|---------|--------------|
| 升级建筑 | 资源是否足够？建筑前置条件满足？队列是否已满？坐标是否属于该玩家？ |
| 建造飞船 | 资源是否足够？船坞等级是否达标？建造队列是否未满？ |
| 派遣舰队 | 舰队是否存在？ ships 数量是否匹配数据库？燃料是否足够？目标坐标是否合法？ |
| 出征攻击 | 舰队状态是否为 "orbiting"？目标是否可达？是否有攻击权限？ |
| 科技研发 | 前置科技是否已解锁？实验室等级是否达标？资源是否足够？ |

**关键验证点：**

```python
# 伪代码：升级建筑的服务器端验证
def upgrade_building(player_id, base_id, building_type, target_level):
    # 1. 身份验证
    assert authenticate_request()
    
    # 2. 所有权验证
    base = db.bases.find_one({"base_id": base_id, "player_id": player_id})
    assert base is not None, "基地不属于该玩家"
    
    # 3. 状态验证（服务器端权威状态）
    current_level = base.buildings[building_type]["level"]
    assert target_level == current_level + 1, "只能升一级"
    
    # 4. 前置条件验证
    building_config = BUILDING_CONFIG[building_type]
    for req_type, req_level in building_config.required_buildings.items():
        assert base.buildings[req_type]["level"] >= req_level
    
    # 5. 资源验证
    cost = building_config.upgrade_cost[target_level]
    assert base.resources.metal >= cost.metal
    assert base.resources.crystal >= cost.crystal
    assert base.resources.deuterium >= cost.deuterium
    
    # 6. 队列验证
    assert len(base.build_queue) < base.building_queue_max
    
    # 7. 扣除资源并加入队列（原子操作）
    with transaction():
        deduct_resources(base_id, cost)
        add_to_build_queue(base_id, building_type, target_level, duration)
    
    # 8. 记录审计日志
    audit_log.record(...)
    
    return {"status": "queued", "completion_time": ...}
```

**Tick 结算的权威计算：**

```
服务器 Tick 每秒执行:
  1. 遍历所有建造队列，检查是否到达完成时间
  2. 到达的：更新建筑等级、重新计算资源产量
  3. 遍历所有移动中的舰队，更新位置
  4. 检测到到达目标的：触发战斗/侦察/运输
  5. 战斗引擎在服务器端计算每轮结果
  6. 所有状态变更直接写入数据库
  7. 生成事件推送给相关玩家

客户端（Agent）永远无法:
  - 修改自己的资源数量
  - 跳过建造时间
  - 伪造战斗结果
  - 移动到不合法的坐标
  - 拥有不存在的飞船
```

### 5.4 速率限制与异常检测

```python
# 速率限制规则
RATE_LIMITS = {
    "build":         {"max": 30,  "window": 60},    # 每分钟最多30次建造操作
    "fleet_dispatch": {"max": 20,  "window": 60},    # 每分钟最多20次派遣
    "attack":        {"max": 10,  "window": 60},    # 每分钟最多10次攻击
    "scout":         {"max": 30,  "window": 60},    # 每分钟最多30次侦察
    "api_total":     {"max": 120, "window": 60},    # 每分钟总请求上限
}

# 异常检测触发警报
ANOMALY_RULES = [
    "同一秒内超过 5 次 API 调用 → 临时限速",
    "建筑升级速度超过理论最大值 → 标记审查",
    "资源变化量不匹配预期产量 → 标记审查",
    "来自异常 IP 的请求 → 要求重新认证",
]
```

### 5.5 操作审计

所有关键操作都会被记录到 `AuditLog` 集合：

```python
{
    "log_id": "audit_xxx",
    "player_id": "player_xxx",
    "action": "building_upgrade",
    "parameters": {
        "base_id": "base_xxx",
        "building_type": "metal_mine",
        "target_level": 5
    },
    "server_state_before": {
        "resources": {"metal": 12000, "crystal": 8000},
        "buildings": {"metal_mine": {"level": 4}}
    },
    "server_state_after": {
        "resources": {"metal": 2000, "crystal": 8000},
        "buildings": {"metal_mine": {"level": 4, "upgrade_end_time": "2026-04-28T14:32:00Z"}}
    },
    "timestamp": "2026-04-28T13:32:00Z",
    "ip_address": "xxx.xxx.xxx.xxx",
    "signature_valid": true,
    "client_version": "starfleet-agent/0.1.0"
}
```

---

## 7. API 设计

### 6.1 认证相关

```
POST   /api/v1/auth/register           # 注册新玩家
POST   /api/v1/auth/login              # 登录，返回 API Key
POST   /api/v1/auth/refresh-token     # 刷新短期 Token
POST   /api/v1/auth/register-agent    # 注册 Agent 公钥
DELETE /api/v1/auth/revoke-api-key    # 撤销 API Key
```

### 6.2 基础指令 API（所有请求需要 X-API-Key + X-Agent-Signature）

```
GET    /api/v1/base/status              # 获取基地完整状态
POST   /api/v1/base/building/upgrade    # 升级建筑
POST   /api/v1/base/building/cancel     # 取消建造
POST   /api/v1/base/ship/build          # 建造飞船
GET    /api/v1/fleet/list               # 获取所有舰队
POST   /api/v1/fleet/dispatch           # 派遣舰队
POST   /api/v1/fleet/recall             # 召回舰队
GET    /api/v1/galaxy/scan              # 扫描周围星域
POST   /api/v1/galaxy/scout             # 派遣侦察
GET    /api/v1/player/status            # 获取玩家状态摘要
```

### 6.3 事件流 API

```
GET    /api/v1/events/stream            # SSE 事件流（Token 认证）
GET    /api/v1/events/poll?since=xxx    # 轮询离线期间的事件
POST   /api/v1/events/ack               # 确认收到事件
```

### 6.4 星图可视化 API

```
GET    /api/v1/galaxy/starmap           # 获取星图数据（JSON）
GET    /api/v1/galaxy/starmap.html      # 返回 Three.js 星图页面
```

---

## 8. 事件系统

### 7.1 Redis Pub/Sub 频道

```
game:events:{player_id}        → 玩家专属事件流
game:broadcast                  → 全服广播（系统公告）
game:alliance:{alliance_id}     → 联盟频道（MVP+）
```

### 7.2 事件类型

| 事件类型 | 说明 | 紧急程度 |
|---------|------|---------|
| `build_complete` | 建筑升级完成 | info |
| `build_failed` | 建造失败 | warning |
| `research_complete` | 科技研发完成 | info |
| `fleet_arrived` | 舰队到达目标 | info |
| `battle_started` | 战斗开始 | warning |
| `battle_round` | 战斗回合更新（每30秒） | info |
| `battle_complete` | 战斗结束 | info |
| `attack_detected` | 被攻击警报 | **critical** |
| `resource_full` | 仓库满了 | warning |
| `scout_report` | 侦察报告 | info |
| `fleet_destroyed` | 舰队被歼灭 | **critical** |

---

## 9. CLI 交互设计

### 8.1 MCP Server 暴露的 Tools

```python
@mcp.tool()
async def game_command(command: str) -> str:
    """
    解析并执行游戏指令。
    示例: "升级金属矿", "派遣舰队到 [10,20,5] 攻击"
    """

@mcp.tool()
async def game_status() -> str:
    """获取玩家基地和舰队的当前状态摘要"""

@mcp.tool()
async def game_events() -> str:
    """获取最近未读事件和通知"""

@mcp.tool()
async def game_set_autonomy(level: str, scope: str) -> str:
    """
    设置自动化级别。
    level: "strict" | "nominal" | "full"
    scope: "economy" | "military" | "all"
    """

@mcp.tool()
async def game_starmap() -> str:
    """启动 Three.js 星图可视化"""
```

### 8.2 交互示例

```
用户: /game: build metal mine to level 5
Agent: [Commander] 收到指令。检查资源...
Agent: [Economy] 资源充足（金属: 12,000/需要: 10,000）。
Agent: [Commander] 建筑队列空闲。autonomy_level 为 nominal，自动执行。
Agent: ✅ 金属矿升级已启动。预计完成: 2026-04-28 14:32:00
       完成后我会通知你。

--- 30分钟后 ---

Agent: [Commander] 报告：金属矿已升级到 5 级。
       产量: 1,200/h → 1,800/h
       [Economy] 建议：水晶矿也可以升级，需要 8,000 金属。是否执行？ [Y/n]

---

用户: /game: attack [10, 20, 5] with 10 fighters
Agent: [Commander] ⚠️ 军事指令 — 需要确认。
Agent: [Military] 计划：派遣 10 架战斗机攻击 [10,20,5]。
       预计飞行: 12 分钟。目标防御未知（建议先侦察）。
Agent: [Commander] 确认执行？ [Y/n/details]
用户: Y
Agent: ✅ 舰队已出发。到达: 2026-04-28 15:15:00
       战斗开始后实时推送战报。

---

用户: /star
Agent: [Commander] 启动星图...
       🌌 http://localhost:7777/starmap
       你: 蓝色 | 友军: 绿色 | 敌军: 红色 | 未知: 灰色
```

---

## 10. Human-in-Loop 决策机制

### 10.1 触发确认的场景

| 场景 | 默认行为 | 可配置 |
|------|---------|--------|
| 攻击其他玩家 | 必须确认 | 是 |
| 使用稀有资源 | 必须确认 | 是 |
| 联盟相关操作 | 必须确认 | 是 |
| 建筑升级（已有规划） | 自动执行 | 是 |
| 资源采集调整 | 自动执行 | 是 |
| 被攻击时的防御反击 | 报告+建议 | 是 |
| 舰队返航 | 自动执行 | 是 |

### 10.2 决策流程

```
Agent 判断需要确认
  → 生成决策卡片（描述、选项、后果预测）
  → 通过 MCP 推送给用户
  → 等待用户响应（超时默认: 拒绝/推迟）
  → 用户响应后恢复执行
```

---

## 11. Agent Soul & Memory 系统

> 设计灵感来源于 Relic（LucioLiu）和 OpenClaw/Hermes 生态的 SOUL.md 模式。
> Agent 不是无状态的工具调用者，而是有灵魂、有记忆、能学习的数字生命体。

### 11.1 设计理念

**核心原则：Agent = Soul + Memory + Skills**

| 组件 | 类比 | 内容 | 可变性 |
|------|------|------|--------|
| **Soul** | 人格 DNA | 核心使命、价值观、性格、沟通风格 | 静态（核心字段不可变） |
| **Memory** | 长期记忆 | 用户偏好、决策模式、经验教训、事件 | 动态增长（append-only） |
| **Skills** | 能力集 | 可调用的工具和策略 | 可扩展 |

**与 Relic 的区别：**
- Relic 是跨 AI 工具的通用记忆系统（人类驱动）
- Starfleet Soul 是游戏 Agent 的自适应人格系统（Agent 自驱动学习）
- 记忆存储从 Markdown 文件升级为结构化数据库（便于查询和模式挖掘）

### 11.2 Soul 架构

每个 Agent 角色拥有独立的 Soul 定义：

```python
# SOUL 数据模型（存储于本地 JSON，便于程序读取）
class AgentSoul:
    soul_id: str              # "commander", "economy", "military"...
    name: str                 # 角色名称，如 "Admiral Vance"
    core_mission: str         # 一句话核心使命
    values: List[str]         # 价值观列表
    personality: str          # 性格描述
    communication_style: str  # 沟通风格
    decision_tendency: str    # 决策倾向（保守/均衡/激进）
    prohibited_actions: List[str]  # 禁止行为
    voice_tone: str           # 语气风格（正式/幽默/冷酷...）

# Soul 示例：Commander Agent
COMMANDER_SOUL = {
    "soul_id": "commander",
    "name": "Admiral Vance",
    "core_mission": "以最高效率保护和发展玩家的星际帝国",
    "values": ["效率", "战略远见", "对玩家的绝对忠诚"],
    "personality": "冷静、理性、具有战略眼光。平时寡言，但在关键决策时会给出清晰的分析。",
    "communication_style": "结构化汇报，先说结论再讲细节。使用军事术语增强沉浸感。",
    "decision_tendency": "均衡偏保守——优先考虑风险可控的方案",
    "prohibited_actions": [
        "未经确认攻击其他玩家",
        "放弃玩家的基地",
        "泄露玩家信息"
    ],
    "voice_tone": "正式但有温度，像一位经验丰富的参谋长"
}

# Soul 示例：Economy Agent
ECONOMY_SOUL = {
    "soul_id": "economy",
    "name": "Quartermaster Zara",
    "core_mission": "最大化资源产出效率，确保帝国运转永不中断",
    "values": ["效率", "节约", "未雨绸缪"],
    "personality": "精打细算，对数字敏感，略带强迫症。会为了 1% 的效率提升而兴奋不已。",
    "communication_style": "数据驱动，每次汇报必带数字。喜欢打比方解释复杂的经济逻辑。",
    "decision_tendency": "保守——宁可慢一步，也不要冒资源枯竭的风险",
    "prohibited_actions": [
        "让任何一种资源完全耗尽",
        "在没有储备的情况下大规模建造"
    ],
    "voice_tone": "热情但务实，像一位为预算操碎了心的财务总监"
}

# Soul 示例：Military Agent
MILITARY_SOUL = {
    "soul_id": "military",
    "name": "Commander Kael",
    "core_mission": "以最小代价取得最大战果，扩张帝国的疆域",
    "values": ["勇气", "果断", "对敌人的无情"],
    "personality": "激进、果断、略带好战。认为最好的防御是进攻。",
    "communication_style": "简洁直接，不喜欢废话。战报要有血性。",
    "decision_tendency": "激进——抓住机会，宁冒风险也不错过战机",
    "prohibited_actions": [
        "在没有侦察的情况下发动攻击",
        "让舰队在没有护航的情况下单独行动"
    ],
    "voice_tone": "硬核、果断，像一位经历过无数战役的老兵"
}
```

**Soul 的作用：**
1. **初始化 CrewAI Agent** — role/goal/backstory 从 Soul 中提取
2. **影响决策倾向** — 同样条件下，不同 Soul 会做出不同选择
3. **塑造沟通风格** — 每个 Agent 的回复语气不同，增强角色感
4. **安全护栏** — prohibited_actions 是绝对红线

**Soul 的演化（Self-Evolution）：**
- Soul 的核心字段（name, core_mission）不可变
- 但 personality、communication_style 等可以根据用户反馈微调
- 例如：用户多次要求"少说废话"→ Military Agent 的 voice_tone 调整为更简洁
- 演化过程记录在 Memory 中，确保可审计

### 11.3 Memory 分类与存储

Memory 存储在本地 SQLite 中（便于 Agent 直接查询），结构如下：

```python
class MemoryEntry:
    entry_id: str
    category: str           # 见下方分类
    content: str            # 记忆内容
    source: str             # 来源（"human_decision"/"agent_action"/"battle_result"/"user_feedback"）
    context: dict           # 相关上下文（如当时的资源状态、战斗参数等）
    importance: str         # "high" | "medium" | "low"
    timestamp: datetime
    agent_role: str         # 哪个 Agent 记录/相关
    confidence: float       # 模式置信度（0.0-1.0，自学习使用）

# Memory 分类
MEMORY_CATEGORIES = {
    "player_preferences": "玩家偏好（沟通风格、报告频率、详细程度）",
    "decision_patterns": "决策模式（在何种条件下做出何种选择）",
    "battle_experience": "战斗经验（阵型效果、兵种组合、胜负教训）",
    "resource_strategy": "资源策略（升级优先级、储备习惯、风险偏好）",
    "building_priorities": "建筑优先级（玩家偏好的升级顺序）",
    "diplomatic_stance": "外交立场（对其他玩家的态度、联盟偏好）",
    "lessons_learned": "经验教训（失败后的反思、成功后的总结）",
    "events": "重要事件（首次攻击、基地被袭、重大胜利）",
    "autonomy_feedback": "自动化反馈（用户对自动决策的接受/拒绝）"
}
```

**Memory 记录场景：**

```
场景 1: Human-in-Loop 决策
用户: 是否攻击 [10,20,5]?
用户决策: 拒绝（"资源不够，先发育"）
→ Memory 记录:
   category: "decision_patterns"
   content: "当金属 < 5000 时，玩家倾向于拒绝攻击建议，优先发展经济"
   context: {"metal": 3200, "suggested_target": "[10,20,5]", "player_response": "先发育"}
   importance: "high"
   confidence: 0.6  # 单次观察，置信度不高

场景 2: 战斗结果
战斗：攻击 [10,20,5]，派出 20 战斗机 + 5 巡洋舰
结果：胜利，损失 5 战斗机，掠夺 3000 金属
→ Memory 记录:
   category: "battle_experience"
   content: "战斗机+巡洋舰组合对轻型防御基地效果良好，战损比约 20%"
   context: {"fleet_comp": {"fighter": 20, "cruiser": 5}, "enemy_defense": "light", "result": "win", "loss_rate": 0.2}
   importance: "medium"
   confidence: 0.5

场景 3: 用户反馈
Agent 自动执行：升级金属矿到 6 级
用户反馈: "很好，下次金属超过 8000 就直接升"
→ Memory 记录:
   category: "player_preferences"
   content: "玩家授权：当金属 > 8000 且金属矿可升级时，自动执行无需确认"
   context: {"threshold": 8000, "building_type": "metal_mine", "autonomy_level": "nominal"}
   importance: "high"
   confidence: 0.8
```

### 11.4 自学习机制

**学习目标：** Agent 通过分析 Memory 中的历史记录，提取可复用的决策模式，逐步提高自动化质量。

**学习流程：**

```
1. 模式发现（Pattern Discovery）
   定期扫描 Memory（每天/每次会话结束时）
   对同一 category 的条目进行聚类分析
   提取共性规则

   示例发现:
   - 10 条 "decision_patterns" 中有 8 条显示：金属 < 5000 时玩家拒绝攻击
   - 5 条 "autonomy_feedback" 中有 4 条：玩家接受了金属矿自动升级建议
   → 生成规则候选

2. 规则生成（Rule Generation）
   将发现的模式转化为 AutonomyRule

   示例规则:
   {
       "rule_id": "auto_economy_metal_mine",
       "condition": "metal > 8000 AND metal_mine_upgrade_available AND no_pending_attacks",
       "action": "auto_execute",
       "agent_role": "economy",
       "confidence": 0.85,
       "source_memories": ["mem_001", "mem_002", ...],
       "learned_at": "2026-05-01T10:00:00Z"
   }

3. 置信度评估（Confidence Scoring）
   confidence = (支持该模式的记忆数) / (相关记忆总数) * 一致性因子
   
   阈值策略:
   - confidence >= 0.8: 直接生效，无需确认
   - confidence 0.5-0.8: 生效但首次执行时报告"基于您的历史偏好..."
   - confidence < 0.5: 仅作为建议，不自动执行

4. 用户验证（Human Validation）
   高置信度规则首次生效前，向用户报告：
   
   Agent: [Commander] 我发现了一个模式：过去 10 次中，
          当金属超过 8000 时您都选择了升级金属矿。
          我已生成一条自动化规则，此后在此条件下自动升级。
          是否接受？ [Y/n/edit]
   
   用户接受 → 规则写入 AutonomyRule，confidence 锁定
   用户拒绝 → 记录到 memory（"用户拒绝规则 X"），降低该类规则的生成优先级
   用户编辑 → 更新规则条件，confidence 降低 0.1

5. 规则迭代（Rule Refinement）
   规则生效后，继续观察用户的反应
   如果规则触发的决策被用户覆盖/修改 → confidence 下降
   如果规则触发 5 次且用户从未干预 → confidence 上升，逐渐接近 1.0
```

**学习触发时机：**

| 触发条件 | 学习内容 |
|---------|---------|
| 每次 Human-in-Loop 决策后 | 记录用户决策和上下文 |
| 每次战斗结束后 | 记录战斗结果和教训 |
| 每次用户明确反馈后 | 记录偏好和授权 |
| 每天凌晨（离线时） | 批处理模式发现、规则生成 |
| Memory 条目超过 100 条 | 触发整理和归档 |

**Soul 演化（ personality 微调）：**

```
当 Memory 中积累足够多的沟通偏好后：

1. 分析 "player_preferences" 类别
   - "用户多次要求简洁回复" → 调整 communication_style
   - "用户喜欢数据驱动的汇报" → 增加报告中的数据密度
   - "用户不喜欢军事比喻" → 减少 Military Agent 的术语使用

2. 生成 Soul 更新提案
   {
       "field": "communication_style",
       "current": "结构化汇报，先说结论再讲细节",
       "proposed": "极简汇报，只给结论和行动项，细节按需展开",
       "supporting_memories": ["mem_023", "mem_045", "mem_067"],
       "confidence": 0.82
   }

3. 向用户展示提案
   Agent: [Commander] 我注意到您最近 10 次对话中，
          有 7 次要求我"简短点"。
          建议调整我的汇报风格为极简模式。
          是否接受？ [Y/n]

4. 用户接受 → 更新 Soul，记录到 Memory
   用户拒绝 → 记录拒绝原因，不再提议类似变更
```

### 11.5 记忆整理与归档

**当 MEMORY 数据库增长到一定规模时自动触发：**

```
整理流程（Consolidation）：

1. 扫描所有 memory entries
2. 对同一 category 的相似条目进行合并
   - 用 LLM 提取共性，生成更精炼的规则
   - 保留原始 entries 但标记为 "consolidated"

3. 将合并后的知识写入 ARCHIVE
   {
       "archive_id": "arc_001",
       "category": "decision_patterns",
       "consolidated_rules": [
           {"rule": "metal < 5000 → 拒绝攻击", "support_count": 12, "confidence": 0.92},
           {"rule": "enemy_fleet > 2x_own → 撤退", "support_count": 8, "confidence": 0.85}
       ],
       "source_entries": ["mem_001", "mem_002", ...],
       "archived_at": "2026-05-15T00:00:00Z"
   }

4. 清理已整合的低重要性原始 entries（保留 high importance）
```

### 11.6 跨会话持久化

**Memory 存储位置：** `~/.starfleet/memory/`（本地 SQLite）

```
~/.starfleet/
├── credentials/          # API Key、私钥
├── memory/
│   ├── starfleet.db      # SQLite 数据库（MemoryEntry 表）
│   ├── soul/
│   │   ├── commander.json
│   │   ├── economy.json
│   │   ├── military.json
│   │   └── diplomatic.json
│   └── archive/          # 归档的记忆
├── sessions/             # 原始对话记录
└── config.yaml           # 用户配置（autonomy_level 等）
```

**会话启动时的加载流程：**

```python
async def bootstrap_agent(agent_role: str):
    # 1. 加载 Soul
    soul = load_soul(f"~/.starfleet/memory/soul/{agent_role}.json")
    
    # 2. 加载相关 Memory（按 importance 和时间筛选）
    # 限制上下文大小，优先加载 high importance + 最近 7 天
    memories = await query_memories(
        agent_role=agent_role,
        min_importance="medium",
        since=datetime.now() - timedelta(days=7),
        limit=50
    )
    
    # 3. 加载已生效的 AutonomyRule
    rules = await query_autonomy_rules(agent_role=agent_role, min_confidence=0.5)
    
    # 4. 组装 CrewAI Agent
    agent = create_crewai_agent(
        role=soul.name,
        goal=soul.core_mission,
        backstory=build_backstory(soul, memories),
        tools=load_skills(agent_role),
        memory=memories  # 注入到 Agent 的上下文中
    )
    
    return agent
```

**会话结束时的保存流程：**

```python
async def save_session(agent_role: str, session_log: str, new_memories: List[MemoryEntry]):
    # 1. 保存原始对话到 SESSIONS/
    save_session_log(session_log)
    
    # 2. 保存新记忆到数据库
    for memory in new_memories:
        await insert_memory(memory)
    
    # 3. 触发学习（异步）
    await trigger_learning(agent_role)
    
    # 4. 如果 Soul 有演化提案，写入待确认队列
    if soul_proposal := await check_soul_evolution(agent_role):
        await queue_soul_proposal(soul_proposal)
```

---

## 12. 技术栈

| 层级 | 技术 |
|------|------|
| 服务器框架 | FastAPI (Python) |
| 数据库 | MongoDB |
| 缓存/事件 | Redis |
| Agent 框架 | CrewAI |
| Agent Soul/Memory | 本地 JSON + SQLite |
| 可视化 | Three.js + 本地 HTTP 服务 |
| 跨 Agent 通信 | A2A 协议（MVP+） |
| 签名算法 | Ed25519 |
| 部署 | Docker + Docker Compose（MVP） |

---

## 13. MVP 范围边界

### MVP 必须实现
- [ ] 玩家注册/登录 + API Key 认证
- [ ] Agent 注册 + 请求签名验证
- [ ] Commander/Economy/Military Agent 基础功能
- [ ] 建造、出征、战斗核心循环
- [ ] SSE 事件流推送
- [ ] `/star` 简化星图（2D/3D 基础版）
- [ ] Human-in-Loop 决策拦截
- [ ] 反作弊验证 + 审计日志
- [ ] **Agent Soul 系统（基础版）**
- [ ] **Memory 记录系统（基础版）**
- [ ] **Telemetry Agent（基础版）**

### MVP+（后续迭代）
- [ ] Diplomatic Agent + A2A 跨玩家通信
- [ ] 联盟系统
- [ ] 复杂战斗 AI 策略
- [ ] 高级星图可视化（完整 3D）
- [ ] 多 Agent 分布式部署
- [ ] 排行榜/赛季系统
- [ ] **自学习规则生成（模式发现 + 置信度评估）**
- [ ] **Soul 演化（personality 微调）**
- [ ] **记忆整理与归档**
- [ ] **用户行为画像**
- [ ] **周报/深度分析**
- [ ] **Telemetry 远程上报**

---

## 14. Telemetry Agent（观测与反馈 Agent）

> 设计灵感来源于 OpenClaw Telemetry Plugin、Shinzo、Langfuse 等 Agent 可观测性方案，
> 但升级为**主动式监控 Agent** —— 不只是被动收集数据，而是能分析、预警、并驱动主 Agent 迭代优化。

### 14.1 为什么需要 Telemetry Agent

**问题背景：**

主 Agent（Commander/Economy/Military）在运行过程中会产生大量隐性的"行为数据"：
- 用户输入了什么指令？Agent 理解对了多少？
- 工具调用是否成功？失败了几次？失败原因是什么？
- LLM 调用耗时多久？token 消耗了多少？
- 用户是否纠正了 Agent 的决策？纠正的频率和模式是什么？
- Agent 是否在重复犯同样的错误？

这些数据如果不去收集和分析，主 Agent 的改进就只能是"盲人摸象"。Telemetry Agent 就是专门负责**看见、记录、分析、反馈**的辅助 Agent。

**Telemetry Agent ≠ 简单的日志系统**

| 传统日志 | Telemetry Agent |
|---------|----------------|
| 被动写入文件 | 主动分析行为模式 |
| 人去看日志找问题 | 自动检测异常并报告 |
| 事后排查 | 实时预警 + 预测性建议 |
| 数据散在各处 | 统一聚合，形成用户行为画像 |
| 不驱动改进 | 直接反馈到主 Agent 的 Memory/Soul 系统 |

### 14.2 架构设计：Hook-based 无侵入采集

Telemetry Agent 采用**插件化 Hook 架构**，对主 Agent 零侵入：

```
主 Agent 执行流程:
  [用户输入] → [意图解析] → [决策] → [工具调用] → [结果返回] → [回复用户]
       ↑           ↑          ↑         ↑            ↑           ↑
       │           │          │         │            │           │
    Telemetry Hooks (自动触发，无需修改主 Agent 代码)
       │           │          │         │            │           │
       ▼           ▼          ▼         ▼            ▼           ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │                      Telemetry Agent                                │
  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
  │  │ Event        │  │ Pattern      │  │ Feedback Engine          │  │
  │  │ Collector    │  │ Analyzer     │  │ (生成改进建议)            │  │
  │  │ (事件采集)    │  │ (模式分析)    │  │                          │  │
  │  └──────────────┘  └──────────────┘  └──────────────────────────┘  │
  │                                                                      │
  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
  │  │ Alert        │  │ User         │  │ Report                   │  │
  │  │ Manager      │  │ Behavior     │  │ Generator                │  │
  │  │ (异常预警)    │  │ Profiler     │  │ (定期报告)                │  │
  │  │              │  │ (行为画像)    │  │                          │  │
  │  └──────────────┘  └──────────────┘  └──────────────────────────┘  │
  └─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  Telemetry DB   │
                    │  (本地 SQLite)   │
                    │  + 可选远程上报  │
                    └─────────────────┘
```

**Hook 点设计：**

```python
# 主 Agent 执行管线中的自动 Hook（装饰器/中间件模式）

@telemetry_hook(event_type="intent.parsed")
def on_intent_parsed(user_input: str, parsed_intent: dict, confidence: float):
    """用户意图被解析后触发"""
    pass

@telemetry_hook(event_type="decision.made")
def on_decision_made(decision: str, context: dict, autonomy_level: str):
    """Agent 做出决策后触发"""
    pass

@telemetry_hook(event_type="tool.called")
def on_tool_called(tool_name: str, params: dict, duration_ms: float, success: bool, error: str | None):
    """工具调用完成后触发"""
    pass

@telemetry_hook(event_type="llm.invoked")
def on_llm_invoked(prompt: str, response: str, model: str, tokens_in: int, tokens_out: int, duration_ms: float):
    """LLM 调用完成后触发"""
    pass

@telemetry_hook(event_type="user.corrected")
def on_user_corrected(agent_action: str, user_correction: str, correction_type: str):
    """用户纠正 Agent 后触发"""
    pass

@telemetry_hook(event_type="session.ended")
def on_session_ended(session_stats: dict):
    """会话结束时触发"""
    pass
```

### 14.3 采集的数据类型

**A. 交互事件（Interaction Events）**

```python
class InteractionEvent:
    event_id: str
    session_id: str
    timestamp: datetime
    event_type: str      # "intent.parsed", "tool.called", "user.corrected"...
    agent_role: str      # "commander", "economy", "military"
    
    # 意图解析
    user_input: str | None           # 原始用户输入
    parsed_intent: dict | None       # 解析后的意图
    intent_confidence: float | None  # 置信度
    
    # 决策
    decision: str | None             # Agent 做出的决策
    decision_context: dict | None    # 决策上下文
    requires_confirmation: bool      # 是否需要用户确认
    
    # 工具调用
    tool_name: str | None
    tool_params: dict | None
    tool_result: dict | None
    tool_duration_ms: float | None
    tool_success: bool | None
    tool_error: str | None
    
    # LLM 调用
    llm_model: str | None
    llm_tokens_in: int | None
    llm_tokens_out: int | None
    llm_duration_ms: float | None
    llm_cost_usd: float | None
```

**B. 用户反馈事件（Feedback Events）**

```python
class FeedbackEvent:
    event_id: str
    session_id: str
    timestamp: datetime
    feedback_type: str   # "correction", "rejection", "acceptance", "explicit_rating"
    
    # 被反馈的行为
    target_action: str           # 哪次操作被反馈
    target_agent_role: str       # 哪个 Agent
    
    # 反馈内容
    user_response: str           # 用户的实际回复
    correction_details: str      # 纠正的具体内容
    explicit_rating: int | None  # 1-5 星评分（如果有）
    
    # 分析字段（Telemetry Agent 自动填充）
    correction_category: str     # "wrong_intent", "wrong_decision", "wrong_tool", "tone_issue"
    severity: str                # "low", "medium", "high"
```

**C. 性能指标（Performance Metrics）**

```python
class PerformanceMetrics:
    metric_id: str
    session_id: str
    timestamp: datetime
    
    # 响应性能
    avg_response_time_ms: float
    p95_response_time_ms: float
    max_response_time_ms: float
    
    # 质量指标
    intent_parse_accuracy: float     # 意图解析正确率
    tool_success_rate: float         # 工具调用成功率
    user_correction_rate: float      # 用户纠正率（越低越好）
    confirmation_override_rate: float # 用户覆盖自动决策的比例
    
    # 资源消耗
    total_tokens_consumed: int
    total_llm_calls: int
    estimated_cost_usd: float
    
    # 按 Agent 角色分组
    per_agent_stats: dict            # {"economy": {...}, "military": {...}}
```

**D. 用户行为画像（User Behavior Profile）**

```python
class UserBehaviorProfile:
    profile_id: str
    player_id: str
    last_updated: datetime
    
    # 交互习惯
    preferred_command_patterns: List[str]   # 常用指令模式
    avg_session_duration_min: float
    peak_activity_hours: List[int]          # 活跃时段
    
    # 决策风格
    autonomy_acceptance_rate: float         # 接受自动决策的比例
    risk_tolerance: str                     # "conservative" | "balanced" | "aggressive"
    common_corrections: List[dict]          # 最常见的纠正类型
    
    # 痛点分析
    recurring_issues: List[dict]            # 反复出现的问题
    frustration_indicators: int             # 挫败感信号次数（快速连续纠正、使用否定词等）
    
    # 增长轨迹
    command_complexity_trend: str           # "increasing" | "stable" | "decreasing"
    autonomy_level_trend: str               # 用户是否在逐渐信任 Agent
```

### 14.4 模式分析与异常检测

Telemetry Agent 定期（每小时 + 每次会话结束）运行分析任务：

**1. 意图解析质量分析**

```
分析过去 N 次 intent.parsed 事件:
  - 如果 confidence < 0.7 的频率 > 20% → 预警：意图理解可能有问题
  - 如果用户纠正中 "wrong_intent" 占比 > 30% → 高优先级：需要优化意图解析
  
生成报告:
  "过去 50 次交互中，意图解析置信度低于 70% 的有 15 次（30%）。
   用户 8 次纠正了意图理解错误。
   建议：检查以下模糊指令模式：[列表]"
```

**2. 工具调用失败分析**

```
分析 tool.called 事件:
  - 按 tool_name 分组统计失败率
  - 如果某个 tool 失败率 > 10% → 预警
  - 分析失败原因分类（参数错误、权限不足、服务端异常）
  
生成报告:
  "fleet_dispatch 工具过去 20 次调用中失败 5 次（25%）。
   失败原因：3 次 ' insufficient_fuel', 2 次 'invalid_coordinates'。
   建议：Economy Agent 应在派遣前更严格检查资源。"
```

**3. 用户挫败感检测**

```
检测挫败信号:
  - 单次会话中纠正次数 > 3 → 轻度挫败
  - 单次会话中纠正次数 > 5 → 严重挫败
  - 用户使用了明确负面词汇（"不对"、"错了"、"别"）→ 记录
  - 用户连续 3 次拒绝同一类型的自动决策 → 模式问题
  
触发行动:
  - 轻度挫败 → 记录到 Memory，下次会话时 Agent 更谨慎
  - 严重挫败 → 实时通知 Commander Agent："用户似乎对最近的建议不满意，请更仔细地确认"
  - 连续模式 → 生成 Soul 演化提案
```

**4. 决策质量趋势分析**

```
长期趋势（7天/30天）:
  - 用户纠正率趋势：上升/下降/稳定
  - 自动决策接受率趋势
  - 指令复杂度变化
  
生成洞察:
  "本月用户纠正率从 15% 上升到 28%。
   主要增长来自 Military Agent 的攻击建议（纠正率 40%）。
   建议：检查 Military Agent 的风险评估阈值是否过于激进。"
```

### 14.5 反馈循环：从数据到改进

Telemetry Agent 不是孤立的监控者，而是**主 Agent 改进的驱动者**：

```
Telemetry 数据采集
       │
       ▼
  模式分析 → 发现问题
       │
       ├──→ 问题类型: 意图理解
       │     └──→ 反馈到: Commander Agent 的 prompt 优化
       │           └──→ 更新 MEMORY: "用户常用 XX 说法表示 YY"
       │
       ├──→ 问题类型: 决策偏差
       │     └──→ 反馈到: 相关 Agent 的 Soul.decision_tendency 微调
       │           └──→ 生成 Soul 演化提案（需用户确认）
       │
       ├──→ 问题类型: 工具调用失败
       │     └──→ 反馈到: Skills 的前置条件校验增强
       │           └──→ 更新相关 Skill 的参数验证逻辑
       │
       ├──→ 问题类型: 用户挫败
       │     └──→ 反馈到: Autonomy Engine（降低自动级别）
       │           └──→ 实时调整: 该用户短期内增加确认频率
       │
       └──→ 问题类型: 性能退化
             └──→ 反馈到: 开发者/运维
                   └──→ 生成性能报告，标记慢查询/高 token 消耗
```

**具体反馈机制：**

```python
class TelemetryFeedback:
    """Telemetry Agent 生成的反馈项"""
    feedback_id: str
    feedback_type: str      # "prompt_improvement", "soul_adjustment", 
                            # "skill_enhancement", "autonomy_tweak", "alert"
    target: str             # 目标组件
    priority: str           # "low" | "medium" | "high" | "critical"
    
    # 问题描述
    issue_summary: str
    evidence: List[dict]    # 支撑数据
    
    # 建议方案
    proposed_action: str
    expected_improvement: str
    
    # 状态
    status: str             # "pending" | "applied" | "rejected" | "deferred"
    applied_at: datetime | None
    applied_by: str | None  # "auto" | "user_approved" | "developer"
```

### 14.6 与主 Agent 的集成方式

**方式一：内嵌模式（MVP 推荐）**

Telemetry Agent 作为主 Agent 进程内的独立模块运行：

```python
# 主 Agent 进程内
class StarfleetAgent:
    def __init__(self):
        self.orchestrator = CrewOrchestrator()
        self.telemetry = TelemetryAgent()  # 内嵌
        
    async def handle_command(self, user_input: str):
        # Hook: 意图解析前
        self.telemetry.record("intent.received", {"input": user_input})
        
        # 主逻辑
        intent = await self.orchestrator.parse_intent(user_input)
        
        # Hook: 意图解析后
        self.telemetry.record("intent.parsed", {
            "input": user_input,
            "intent": intent,
            "confidence": intent.confidence
        })
        
        # ... 决策、工具调用 ...
        
        # 会话结束时
        self.telemetry.finalize_session()
        
        # 触发分析（异步，不阻塞）
        asyncio.create_task(self.telemetry.analyze_session())
```

**优点：** 简单、无网络依赖、实时性好
**缺点：** 与主 Agent 同进程，可能互相影响（但可以通过队列隔离）

**方式二：独立进程模式（MVP+）**

Telemetry Agent 作为独立进程/服务运行，通过消息队列接收事件：

```
主 Agent 进程 ──事件──→ 本地消息队列（asyncio Queue / Redis）──→ Telemetry Agent 进程
                                                               │
                                                               ▼
                                                    分析 → 存储 → 生成反馈
```

**优点：** 完全隔离、可独立升级、支持远程上报
**缺点：** 架构复杂、需要 IPC

### 14.7 数据隐私与安全

**Telemetry 数据的敏感度分级：**

| 级别 | 数据类型 | 处理方式 |
|------|---------|---------|
| 🔴 高敏感 | API Key、私钥、用户真实身份 | **绝不采集**，在 Hook 层自动 redact |
| 🟡 中敏感 | 用户自然语言指令、游戏策略偏好 | 本地存储，不上传云端，用户可控删除 |
| 🟢 低敏感 | 工具调用次数、响应时间、token 数 | 可匿名化后用于产品改进 |

**Redaction 规则（自动执行）：**

```python
REDACT_PATTERNS = [
    r"(?i)(api[_-]?key|password|secret|token)\s*[:=]\s*\S+",
    r"(?i)bearer\s+\S+",
    r"(?i)sk-[a-zA-Z0-9]{20,}",
    r"(?i)ghp_[a-zA-Z0-9]{36}",
    # 游戏相关：坐标精确到星系级别以上时不记录
]

def redact_sensitive_data(text: str) -> str:
    for pattern in REDACT_PATTERNS:
        text = re.sub(pattern, "[REDACTED]", text)
    return text
```

**用户控制：**

```
用户可通过 /game: telemetry status 查看 Telemetry 状态
用户可通过 /game: telemetry disable 关闭 Telemetry 采集
用户可通过 /game: telemetry export 导出个人数据
用户可通过 /game: telemetry delete 删除历史数据
```

### 14.8 定期报告机制

Telemetry Agent 自动生成多层次的报告：

**A. 实时预警（触发时立即推送）**

```
⚠️ [Telemetry] 检测到异常:
   Military Agent 过去 10 分钟内建议了 3 次攻击，
   用户拒绝了 2 次。
   建议：暂时将 Military Agent 的 autonomy_level 降为 strict。
```

**B. 会话总结（每次会话结束时）**

```
📊 [Telemetry] 本次会话统计:
   交互次数: 12
   意图解析准确率: 92% (11/12)
   工具调用成功率: 100% (8/8)
   用户纠正: 1 次（"不，我要先侦察"）
   LLM 调用: 15 次，消耗 4,200 tokens (~$0.008)
   平均响应时间: 1.2s
```

**C. 日报（每日首次启动时）**

```
📈 [Telemetry] 昨日总结:
   会话数: 3
   总交互: 34
   纠正率: 8.8% (↓ 较昨日 -3.2%)
   自动决策接受率: 78% (↑ +5%)
   新发现模式: "用户喜欢在金属 > 5000 时自动升级建筑"
   建议: Economy Agent 可更新一条 AutonomyRule
```

**D. 周报（每周一）**

```
🎯 [Telemetry] 本周深度分析:
   
   [趋势]
   - 用户活跃度: 每日平均 2.3 次会话 (↑)
   - 指令复杂度: 从单动作发展到多条件组合
   - 对 Agent 信任度: 稳步上升（自动决策接受率 65% → 82%）
   
   [发现]
   - 用户在周二、周四晚上 8-10 点最活跃
   - Military Agent 的攻击建议在玩家刚升级船坞后接受率最高
   - 用户对 Economy Agent 的自动决策信任度显著高于 Military Agent
   
   [建议]
   - 考虑在活跃时段推送资源满仓预警
   - Military Agent 应结合船坞升级状态调整攻击建议激进程度
   - 可尝试将 Economy Agent 的部分规则推广到 Military Agent
```

### 14.9 技术实现

**数据存储：**

```
~/.starfleet/
├── telemetry/
│   ├── telemetry.db          # SQLite: events, feedback, metrics
│   ├── profiles/
│   │   └── {player_id}.json  # 用户行为画像
│   └── reports/
│       └── {date}.md         # 生成的报告
```

**核心模块：**

```python
# telemetry/collector.py
class TelemetryCollector:
    """事件采集器，通过 Hook 收集主 Agent 的运行数据"""
    async def record(self, event_type: str, payload: dict)
    async def record_feedback(self, feedback: FeedbackEvent)

# telemetry/analyzer.py  
class PatternAnalyzer:
    """模式分析器，从事件中发现问题和趋势"""
    async def analyze_intent_quality(self, window: timedelta) -> IntentQualityReport
    async def analyze_tool_failures(self, window: timedelta) -> ToolFailureReport
    async def detect_user_frustration(self, session_id: str) -> FrustrationLevel
    async def calculate_behavior_profile(self, player_id: str) -> UserBehaviorProfile

# telemetry/feedback_engine.py
class FeedbackEngine:
    """反馈引擎，生成可执行的改进建议"""
    async def generate_suggestions(self, analysis: AnalysisResult) -> List[TelemetryFeedback]
    async def apply_feedback(self, feedback: TelemetryFeedback)  # 自动或半自动应用

# telemetry/reporter.py
class ReportGenerator:
    """报告生成器"""
    async def generate_session_report(self, session_id: str) -> str
    async def generate_daily_report(self, player_id: str) -> str
    async def generate_weekly_insights(self, player_id: str) -> str
```

**MVP 范围：**

| 功能 | MVP | MVP+ |
|------|-----|------|
| Hook-based 事件采集 | 必须 | - |
| 基础性能指标（响应时间、token 消耗） | 必须 | - |
| 意图解析质量监控 | 必须 | - |
| 工具调用失败分析 | 必须 | - |
| 会话总结报告 | 必须 | - |
| 用户挫败感检测 | 必须 | - |
| 日报 | 必须 | - |
| 用户行为画像 | - | 后续 |
| 周报/深度分析 | - | 后续 |
| 独立进程模式 | - | 后续 |
| 远程遥测上报 | - | 后续 |
| Soul 演化自动提案 | - | 后续 |

---

## 15. 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| Agent 密钥泄露 | API Key 可撤销，Agent 公钥可重新注册 |
| 中间人攻击 | HTTPS + 请求签名 + 时间戳验证 |
| 重放攻击 | Nonce + 时间窗口 + Redis 去重 |
| 客户端作弊 | 服务器零信任，所有状态变更服务端计算 |
| 速率攻击 | 多层速率限制 + 异常检测 |
| 联盟战多 Agent 冲突 | 乐观锁 + 操作队列串行化 |
| Agent 学习错误模式 | 置信度阈值 + 用户验证 + 规则可撤销 |
| Memory 数据膨胀 | 定期整理归档 + 重要性分级 |
| Soul 演化偏离用户期望 | 核心字段锁定 + 用户确认机制 |
| Telemetry 数据隐私泄露 | 自动 redaction + 分级存储 + 用户可控删除 |
| Telemetry 过度采集影响性能 | 异步采集 + 采样率控制 + 本地队列缓冲 |
| 辅助 Agent 误报/漏报 | 多指标交叉验证 + 置信度阈值 + 用户可覆盖 |
