# C1 Spec — "能自动的游戏"

**Goal:** Agent 能执行自动化任务，减少用户的重复操作。验证核心假设：自动化是否减少了用户的重复操作？

**Prerequisite:** MVP 已完成且核心问题得到肯定回答

**Time Estimate:** 2-3 weeks

**Core Question:** 自动化是否减少了用户的重复操作？

---

## 1. 新增功能清单

### 1.1 必须实现（C1）

- [ ] **自动化建筑队列** — Agent 可以在用户离线时自动升级建筑
- [ ] **自动化飞船建造** — Agent 可以在用户离线时自动建造飞船
- [ ] **Autonomy Engine** — 可配置的自动化级别（strict / nominal / full）
- [ ] **Economy Agent 拆分** — 从单 Agent 拆分为 Commander + Economy
- [ ] **Redis 事件总线** — 服务器事件推送，支持离线通知
- [ ] **SSE 事件流** — 实时事件推送（替代轮询）
- [ ] **Ed25519 签名验证** — Agent 实例级认证
- [ ] **Telemetry 基础版** — 记录操作日志、意图解析质量、工具失败率
- [ ] **Human-in-Loop 增强** — 可配置的确认规则（哪些操作需要确认）

### 1.2 明确不做（C1）

- [ ] Military Agent 拆分（仍然作为 Commander 的工具）
- [ ] 战斗引擎（PvP/PvE）
- [ ] 科技研发系统
- [ ] MongoDB（SQLite 仍然够用）
- [ ] Soul 自学习（仍然静态）
- [ ] Memory 自学习（仍然简单 preferences）
- [ ] Three.js 星图
- [ ] 联盟系统
- [ ] A2A 通信

---

## 2. 架构变化

```
C1 新增组件:

Agent 层:
  ├── Commander Agent (决策路由)
  │     └── 判断：自主执行 or 请求确认
  │
  └── Economy Agent (自动化执行)
        └── 建筑队列管理、飞船建造、资源优化

通信层:
  ├── HTTP Client + 签名
  └── WebSocket/SSE (替代轮询)

服务器层:
  ├── Redis (事件总线)
  └── Tick Scheduler (增强)

Telemetry:
  └── 简单 SQLite 表 (操作记录 + 基础统计)
```

---

## 3. Autonomy Engine

### 3.1 自动化级别

```python
class AutonomyLevel:
    STRICT = "strict"    # 所有操作都需要确认
    NOMINAL = "nominal"  # 低风险自动执行，高风险确认（默认）
    FULL = "full"        # 几乎所有操作都自动执行，只在极端情况确认
```

### 3.2 确认规则（可配置）

```python
DEFAULT_CONFIRMATION_RULES = {
    # action: (requires_confirmation, min_autonomy_level)
    "building_upgrade": (False, "nominal"),  # 建筑升级在 nominal 以上自动
    "ship_build": (False, "nominal"),        # 飞船建造在 nominal 以上自动
    "fleet_dispatch": (True, "full"),        # 舰队派遣在 full 以下都要确认
    "fleet_attack": (True, "full"),          # 攻击永远要确认（除非 full）
    "fleet_scout": (False, "nominal"),       # 侦察在 nominal 以上自动
    "resource_gather": (False, "nominal"),   # 资源采集自动
}

# 用户可以覆盖
class UserPreferences:
    autonomy_level: str = "nominal"
    custom_rules: dict = {}  # 覆盖默认规则
```

### 3.3 自动化决策流程

```
用户输入指令
  │
  ├──→ 如果是明确指令（"升级金属矿"）
  │     └──→ 检查 autonomy_level
  │           ├──→ strict: 请求确认
  │           ├──→ nominal: 检查规则，低风险自动执行
  │           └──→ full: 自动执行
  │
  └──→ 如果是模糊指令（"优化我的基地"）
        └──→ Economy Agent 生成计划
              └──→ 逐个检查每项是否需要确认
                    └──→ 需要确认的：生成决策卡片给用户
                    └──→ 不需要的：直接执行
```

### 3.4 离线自动化

```python
# 用户设置自动化任务后离线
# Economy Agent 持续运行（作为后台进程）

class OfflineAutomation:
    """Economy Agent 在后台持续监控和执行"""
    
    async def run(self):
        while True:
            # 检查是否有可执行的建筑升级
            await self.check_building_upgrades()
            
            # 检查是否有可执行的飞船建造
            await self.check_ship_builds()
            
            # 检查资源是否满仓，调整采集
            await self.optimize_resource_gathering()
            
            # 处理新事件
            await self.process_events()
            
            await asyncio.sleep(60)  # 每分钟检查一次
```

---

## 4. Economy Agent

### 4.1 Role

```
You are the Economy Officer, responsible for optimizing resource production and construction.

Your tasks:
- Monitor resource levels and production rates
- Queue building upgrades based on priority
- Queue ship construction based on needs
- Ensure resources never sit idle
- Report completed tasks and upcoming plans

Rules:
- NEVER start an upgrade if it would deplete resources below 20% reserve
- Prioritize resource production buildings over military buildings
- Always inform the player of what was done automatically
- If a planned action fails (insufficient resources), report it and adjust plan
```

### 4.2 自动化策略（硬编码）

```python
ECONOMY_STRATEGY = {
    "building_priority": [
        "metal_mine",
        "crystal_mine", 
        "deuterium_synthesizer",
        "shipyard",
        "research_lab"
    ],
    "resource_reserve_ratio": 0.2,  # 保留 20% 资源不用于建造
    "max_queue_length": 5,          # 最多同时排队 5 个项目
    "ship_priority": "fighter",     # 优先建造战斗机
}
```

### 4.3 与 Commander Agent 的协作

```
Commander Agent 负责:
- 解析用户意图
- 路由到 Economy Agent 或自己处理
- 军事相关决策
- 报告生成和呈现

Economy Agent 负责:
- 所有经济/建造相关操作
- 离线自动化
- 资源优化建议

通信方式:
- 同进程内直接调用（非 A2A）
- Economy Agent 完成后向 Commander 报告
```

---

## 5. Redis 事件总线

### 5.1 频道设计

```
game:events:{player_id}     → 玩家专属事件
```

### 5.2 事件类型（新增）

```python
# 服务器发布的事件
class ServerEvent:
    BUILD_COMPLETE = "build_complete"
    SHIP_COMPLETE = "ship_complete"
    RESOURCE_FULL = "resource_full"          # 仓库满了
    FLEET_ARRIVED = "fleet_arrived"
    AUTO_ACTION_DONE = "auto_action_done"     # Economy Agent 自动完成了某操作
    AUTO_ACTION_FAILED = "auto_action_failed" # Economy Agent 自动操作失败
```

### 5.3 客户端事件接收

```python
class EventClient:
    """接收服务器推送的事件"""
    
    async def connect_sse(self):
        """SSE 长连接"""
        async with httpx.AsyncClient() as client:
            async with client.stream("GET", f"{server}/events/stream", 
                                     headers={"Authorization": f"Bearer {token}"}) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        event = json.loads(line[6:])
                        await self.handle_event(event)
    
    async def handle_event(self, event):
        if event["type"] == "build_complete":
            await self.notify_user(f"✅ {event['item']} completed!")
        elif event["type"] == "resource_full":
            await self.notify_user(f"⚠️ {event['resource']} warehouse is full!")
        elif event["type"] == "auto_action_done":
            await self.notify_user(f"🤖 Auto: {event['description']}")
```

---

## 6. 签名验证

### 6.1 Agent 密钥对

```python
# Agent 首次运行时生成
import nacl.signing

signing_key = nacl.signing.SigningKey.generate()
verify_key = signing_key.verify_key

# 公钥注册到服务器
await client.post("/api/v1/auth/register-agent", 
                  json={"public_key": verify_key.encode().hex()})

# 私钥保存到本地（只读权限）
# ~/.starfleet/credentials/agent_private_key
```

### 6.2 请求签名

```python
def sign_request(method: str, path: str, body: str, timestamp: int, nonce: str) -> str:
    payload = f"{method}|{path}|{body}|{timestamp}|{nonce}"
    signed = signing_key.sign(payload.encode())
    return signed.signature.hex()

# Headers
headers = {
    "X-API-Key": api_key,
    "X-Agent-Signature": signature,
    "X-Timestamp": str(timestamp),
    "X-Nonce": nonce,
}
```

---

## 7. Telemetry 基础版

### 7.1 数据模型（SQLite 表）

```sql
-- 操作记录
CREATE TABLE telemetry_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id TEXT NOT NULL,
    session_id TEXT,
    action_type TEXT NOT NULL,       -- 'intent_parsed', 'tool_called', 'user_confirmed'
    agent_role TEXT,                 -- 'commander', 'economy'
    tool_name TEXT,
    success BOOLEAN,
    error_message TEXT,
    duration_ms INTEGER,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 意图解析质量
CREATE TABLE telemetry_intents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id TEXT NOT NULL,
    user_input TEXT,
    parsed_intent TEXT,
    confidence REAL,
    was_correct BOOLEAN,             -- 用户是否纠正了意图
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 7.2 统计指标（每天生成）

```python
async def generate_daily_stats(player_id: str, date: date):
    """生成每日统计报告"""
    return {
        "date": date.isoformat(),
        "total_interactions": await count_actions(player_id, date),
        "tool_success_rate": await calc_success_rate(player_id, date),
        "avg_response_time_ms": await calc_avg_response_time(player_id, date),
        "intent_accuracy": await calc_intent_accuracy(player_id, date),
        "auto_actions_count": await count_auto_actions(player_id, date),
        "user_corrections_count": await count_corrections(player_id, date),
    }
```

### 7.3 报告输出

```
📊 Daily Stats (2026-05-01)
   Interactions: 24
   Tool Success Rate: 96% (23/24)
   Avg Response Time: 1.2s
   Intent Accuracy: 88% (21/24 correct)
   Auto Actions: 8
   User Corrections: 3
   
   Top corrected intents:
   - "build" was misinterpreted as "upgrade" (2 times)
```

---

## 8. 项目结构变化

```
starfleet/
├── src/
│   └── starfleet/
│       ├── agent/
│       │   ├── __init__.py
│       │   ├── commander.py      # Commander Agent
│       │   ├── economy.py        # Economy Agent (NEW)
│       │   ├── soul.py           # Static soul (expanded)
│       │   ├── autonomy.py       # Autonomy Engine (NEW)
│       │   └── tools.py          # Tool definitions
│       ├── client/
│       │   ├── __init__.py
│       │   ├── game_client.py    # HTTP client
│       │   ├── events.py         # SSE client (NEW)
│       │   └── signer.py         # Request signing (NEW)
│       ├── server/
│       │   ├── __init__.py
│       │   ├── main.py
│       │   ├── auth.py           # + Agent key registration
│       │   ├── base.py
│       │   ├── fleet.py
│       │   ├── galaxy.py
│       │   ├── tick.py
│       │   ├── events.py         # Event publishing (NEW)
│       │   └── db.py
│       ├── telemetry/
│       │   ├── __init__.py
│       │   ├── collector.py      # Event collection (NEW)
│       │   └── reporter.py       # Stats generation (NEW)
│       └── mcp_server.py
```

---

## 9. Definition of Done

- [ ] Economy Agent 自动完成建筑升级（nominal 模式下无需确认）
- [ ] Economy Agent 自动完成飞船建造
- [ ] 用户可以设置 autonomy_level（strict/nominal/full）
- [ ] 用户可以配置哪些操作需要确认
- [ ] 离线时 Economy Agent 继续执行自动化任务
- [ ] 事件通过 SSE 实时推送到客户端
- [ ] 请求包含 Ed25519 签名验证
- [ ] Telemetry 记录每日操作统计
- [ ] 每日报告显示意图准确率、工具成功率等
- [ ] 单元测试覆盖率 ≥ 80%
- [ ] ruff + mypy 通过

---

## 10. 升级路径

| 从 | 到 | 说明 |
|----|-----|------|
| 单 Agent | Commander + Economy | 新增 economy.py，修改 agent 路由逻辑 |
| 轮询 | SSE | 新增 events.py，保留轮询作为 fallback |
| API Key | API Key + 签名 | 新增 signer.py，向后兼容 |
| 无 Telemetry | 基础 Telemetry | 新增 telemetry/ 目录 |
| 无 Autonomy | Autonomy Engine | 新增 autonomy.py |
