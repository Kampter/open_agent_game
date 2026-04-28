# C2 Spec — "有性格的游戏"

**Goal:** Agent 有鲜明的个性和记忆，能学习用户习惯，增强沉浸感。验证核心假设：Agent 的个性是否增强了沉浸感？

**Prerequisite:** C1 已完成且核心问题得到肯定回答

**Time Estimate:** 2-3 weeks

**Core Question:** Agent 的个性是否增强了沉浸感？

---

## 1. 新增功能清单

### 1.1 必须实现（C2）

- [ ] **完整的 Soul 系统** — 每个 Agent 有独立 personality、voice、决策倾向
- [ ] **Memory 系统** — 结构化记录用户偏好、决策模式、经验教训
- [ ] **Soul 驱动的对话** — Agent 回复体现 personality（军事术语、经济术语等）
- [ ] **自学习规则（基础版）** — 从用户行为中提取简单模式，生成 AutonomyRule
- [ ] **Military Agent 拆分** — Commander + Economy + Military 三 Agent
- [ ] **Three.js 简化星图** — 本地 HTTP 服务渲染基础 3D 星图
- [ ] **MongoDB 迁移** — 如果 SQLite 性能不足，迁移到 MongoDB
- [ ] **Redis 缓存** — 引入 Redis 作为缓存层

### 1.2 明确不做（C2）

- [ ] 完整的 Soul 演化（personality 自动微调）
- [ ] 高级 Memory 整理与归档
- [ ] 完整的 Telemetry Agent（挫败感检测、行为画像）
- [ ] PvP 战斗引擎
- [ ] 联盟系统
- [ ] A2A 通信

---

## 2. 架构变化

```
C2 新增组件:

Agent 层:
  ├── Commander Agent
  │     └── 决策路由 + 报告生成
  ├── Economy Agent
  │     └── 自动化 + 资源优化
  └── Military Agent (NEW)
        └── 舰队调度 + 出征策略 + 战斗建议

Soul/Memory 层 (NEW):
  ├── Soul Store (JSON files per agent)
  ├── Memory Store (SQLite)
  └── Learning Engine (基础版)

可视化层 (NEW):
  └── Starmap Server (Three.js)

数据层升级:
  ├── MongoDB (可选，如果 SQLite 不够)
  └── Redis (缓存 + session)
```

---

## 3. Soul 系统

### 3.1 Soul 定义（JSON 文件）

```json
// ~/.starfleet/soul/commander.json
{
  "soul_id": "commander",
  "name": "Admiral Vance",
  "core_mission": "以最高效率保护和发展玩家的星际帝国",
  "values": ["效率", "战略远见", "对玩家的绝对忠诚"],
  "personality": "冷静、理性、具有战略眼光。平时寡言，但在关键决策时会给出清晰的分析。",
  "communication_style": "结构化汇报，先说结论再讲细节。使用军事术语增强沉浸感。",
  "decision_tendency": "balanced",
  "voice_tone": "正式但有温度，像一位经验丰富的参谋长",
  "greeting": "Commander here. Status report ready.",
  "farewell": "Standing by for further orders.",
  "signature_phrases": [
    "Affirmative.",
    "Acknowledged.",
    "Tactical analysis complete.",
    "Recommend course of action: {action}"
  ],
  "prohibited_actions": [
    "未经确认攻击其他玩家",
    "放弃玩家的基地",
    "泄露玩家信息"
  ]
}
```

```json
// ~/.starfleet/soul/economy.json
{
  "soul_id": "economy",
  "name": "Quartermaster Zara",
  "core_mission": "最大化资源产出效率，确保帝国运转永不中断",
  "values": ["效率", "节约", "未雨绸缪"],
  "personality": "精打细算，对数字敏感，略带强迫症。会为了 1% 的效率提升而兴奋不已。",
  "communication_style": "数据驱动，每次汇报必带数字。喜欢打比方解释复杂的经济逻辑。",
  "decision_tendency": "conservative",
  "voice_tone": "热情但务实，像一位为预算操碎了心的财务总监",
  "greeting": "Quartermaster Zara reporting. Numbers look good today.",
  "signature_phrases": [
    "That's a {percent}% improvement!",
    "Running the numbers...",
    "At current rates, we'll have {resource} in {time}.",
    "Budget-wise, this makes perfect sense."
  ]
}
```

```json
// ~/.starfleet/soul/military.json
{
  "soul_id": "military",
  "name": "Commander Kael",
  "core_mission": "以最小代价取得最大战果，扩张帝国的疆域",
  "values": ["勇气", "果断", "对敌人的无情"],
  "personality": "激进、果断、略带好战。认为最好的防御是进攻。",
  "communication_style": "简洁直接，不喜欢废话。战报要有血性。",
  "decision_tendency": "aggressive",
  "voice_tone": "硬核、果断，像一位经历过无数战役的老兵",
  "greeting": "Kael here. What's the target?",
  "signature_phrases": [
    "Lock and load.",
    "That's a kill.",
    "No mercy.",
    "Fleet standing by for orders."
  ]
}
```

### 3.2 Soul 注入 Prompt

```python
def build_system_prompt(soul: Soul) -> str:
    return f"""You are {soul.name}, {soul.core_mission}.

Personality: {soul.personality}

Communication style: {soul.communication_style}

Voice: {soul.voice_tone}

When responding:
- Use your signature phrases naturally
- Maintain your personality consistently
- {soul.name.split()[0]} never {soul.prohibited_actions[0].lower()}

Greeting style: "{soul.greeting}"
"""
```

### 3.3 对话示例

```
用户: /game: status

Commander (Admiral Vance):
"Commander here. Status report ready.

SITREP:
• Metal: 12,400 (+45/h) — Capacity at 62%
• Crystal: 8,200 (+30/h) — Capacity at 41%
• Fleet: 12 fighters, 3 cruisers — All docked and ready

RECOMMENDATION:
Metal mine upgrade to L5 available. Cost: 10,000M. Time: 2h 15m.
Tactical analysis complete. Recommend course of action: proceed with upgrade.

Standing by for further orders."
```

```
用户: /game: build 10 fighters

Economy (Quartermaster Zara):
"Quartermaster Zara reporting. Numbers look good today.

Running the numbers... 10 fighters will cost:
• Metal: 30,000
• Crystal: 10,000

Current reserves: 12,400M / 8,200C

Budget-wise, this doesn't make perfect sense yet. At current rates, we'll have enough metal in 6h 30m.

Recommend: Queue for auto-build when resources reach threshold?"
```

---

## 4. Memory 系统

### 4.1 Memory 存储（SQLite）

```sql
CREATE TABLE memories (
    memory_id TEXT PRIMARY KEY,
    player_id TEXT NOT NULL,
    category TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT,           -- 'human_decision', 'agent_action', 'user_feedback'
    context TEXT,          -- JSON
    importance TEXT,       -- 'high', 'medium', 'low'
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_memories_player ON memories(player_id);
CREATE INDEX idx_memories_category ON memories(category);
```

### 4.2 Memory 分类

```python
MEMORY_CATEGORIES = [
    "player_preferences",    # 用户偏好
    "decision_patterns",     # 决策模式
    "building_priorities",   # 建筑优先级
    "resource_strategy",     # 资源策略
    "autonomy_feedback",     # 自动化反馈
    "communication_style",   # 沟通风格偏好
]
```

### 4.3 自动记录场景

```python
# 场景 1: 用户纠正了 Agent
async def on_user_correction(agent_action: str, user_response: str):
    await save_memory(
        player_id=player_id,
        category="autonomy_feedback",
        content=f"User corrected: {agent_action} → {user_response}",
        source="user_feedback",
        importance="high"
    )

# 场景 2: 用户接受了自动建议
async def on_auto_accepted(action: str, context: dict):
    await save_memory(
        player_id=player_id,
        category="autonomy_feedback",
        content=f"User accepted auto action: {action}",
        source="agent_action",
        importance="medium"
    )

# 场景 3: 用户拒绝了自动建议
async def on_auto_rejected(action: str, reason: str):
    await save_memory(
        player_id=player_id,
        category="autonomy_feedback",
        content=f"User rejected auto action: {action}. Reason: {reason}",
        source="user_feedback",
        importance="high"
    )
```

### 4.4 Memory 注入 Prompt

```python
async def get_relevant_memories(player_id: str, query: str) -> List[str]:
    """获取与当前上下文相关的记忆"""
    # 简单实现：按时间倒序取最近 20 条高重要性记忆
    memories = await db.query(
        """
        SELECT content FROM memories 
        WHERE player_id = ? 
        ORDER BY 
            CASE importance WHEN 'high' THEN 3 WHEN 'medium' THEN 2 ELSE 1 END DESC,
            timestamp DESC
        LIMIT 20
        """,
        (player_id,)
    )
    return [m["content"] for m in memories]

def build_prompt_with_memory(soul: Soul, memories: List[str]) -> str:
    memory_text = "\n".join(f"- {m}" for m in memories) if memories else "No prior memories."
    
    return f"""{build_system_prompt(soul)}

What you remember about this player:
{memory_text}

Use these memories to personalize your responses and decisions.
"""
```

---

## 5. 自学习规则（基础版）

### 5.1 简单模式提取

```python
class SimpleLearning:
    """基础版：从用户行为中提取简单规则"""
    
    async def extract_patterns(self, player_id: str) -> List[AutonomyRule]:
        # 统计过去 30 天的行为
        stats = await self.get_behavior_stats(player_id, days=30)
        
        rules = []
        
        # 模式 1: 用户多次接受同一种自动操作
        for action_type, accept_rate in stats.acceptance_rates.items():
            if accept_rate > 0.8:
                rules.append(AutonomyRule(
                    action=action_type,
                    condition="always",
                    auto_execute=True,
                    confidence=accept_rate,
                    source="learned"
                ))
        
        # 模式 2: 用户总是在资源达到 X 时升级建筑
        resource_patterns = await self.find_resource_patterns(player_id)
        for pattern in resource_patterns:
            rules.append(AutonomyRule(
                action="building_upgrade",
                condition=f"{pattern.resource} > {pattern.threshold}",
                auto_execute=True,
                confidence=pattern.confidence,
                source="learned"
            ))
        
        return rules
```

### 5.2 规则确认

```
Agent: "I've noticed a pattern in your play style:

• You accept metal mine auto-upgrades 92% of the time
• You tend to upgrade when metal > 8,000

I've generated an automation rule:
'When metal > 8,000 and metal mine can be upgraded, auto-execute'

Confidence: 92%

Accept this rule? [Y/n/edit]"
```

---

## 6. Military Agent

### 6.1 Role

```
You are Commander Kael, the military advisor.

Your tasks:
- Analyze fleet composition and readiness
- Recommend attack targets based on intelligence
- Calculate optimal fleet compositions
- Provide tactical assessments

Decision tendency: Aggressive (you believe in preemptive strikes)

Rules:
- ALWAYS recommend scouting before attacking unknown targets
- ALWAYS present risks honestly, even if you favor aggression
- NEVER suggest attacks that would leave the base undefended
- Use military jargon and be direct
```

### 6.2 新增工具

```python
{
    "name": "analyze_fleet_strength",
    "description": "Analyze fleet composition and estimate combat strength"
},
{
    "name": "get_target_intel",
    "description": "Get intelligence on a target system (requires prior scout)"
},
{
    "name": "calculate_fleet_composition",
    "description": "Recommend optimal fleet composition for a mission"
}
```

---

## 7. Three.js 简化星图

### 7.1 本地 HTTP 服务

```python
# starfleet/visualization/starmap_server.py
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

starmap_app = FastAPI()

@starmap_app.get("/", response_class=HTMLResponse)
async def get_starmap():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
        <style>body { margin: 0; overflow: hidden; background: #000; }</style>
    </head>
    <body>
        <script>
            // Simple 3D starfield
            // Show player position, nearby systems
            // Clickable star markers
            // Basic camera controls (rotate, zoom)
        </script>
    </body>
    </html>
    """

# Run on localhost:7777
```

### 7.2 MCP Tool

```python
@mcp.tool()
async def game_starmap() -> str:
    """Launch the 3D starmap visualization"""
    import webbrowser
    webbrowser.open("http://localhost:7777")
    return "🌌 Starmap opened at http://localhost:7777"
```

---

## 8. 数据层升级

### 8.1 MongoDB 迁移（可选）

```python
# 如果 SQLite 性能不足，支持 MongoDB
# 通过配置切换

class Database:
    def __init__(self, config):
        if config.db_type == "sqlite":
            self.impl = SQLiteImpl(config.sqlite_path)
        elif config.db_type == "mongodb":
            self.impl = MongoImpl(config.mongodb_uri)
    
    async def get_player(self, player_id: str):
        return await self.impl.get_player(player_id)
```

### 8.2 Redis 引入

```python
# 缓存热点数据
# Session 存储
# 事件发布/订阅

redis = aioredis.from_url("redis://localhost")

async def cache_player_status(player_id: str, status: dict):
    await redis.setex(f"player:{player_id}:status", 300, json.dumps(status))

async def get_cached_player_status(player_id: str) -> dict | None:
    cached = await redis.get(f"player:{player_id}:status")
    return json.loads(cached) if cached else None
```

---

## 9. Definition of Done

- [ ] 每个 Agent 有独立的 Soul（personality、voice、签名语）
- [ ] Agent 回复体现各自 personality（Commander 正式、Zara 数据驱动、Kael 硬核）
- [ ] Memory 系统自动记录用户偏好和决策
- [ ] Agent 能在对话中引用相关记忆
- [ ] 自学习能从用户行为中提取简单模式
- [ ] 用户可以接受/拒绝/编辑生成的自动化规则
- [ ] Military Agent 独立运行，提供战术建议
- [ ] Three.js 星图可本地渲染基础 3D 视图
- [ ] 支持 MongoDB 作为可选数据库后端
- [ ] Redis 用于缓存和事件总线
- [ ] 单元测试覆盖率 ≥ 80%

---

## 10. 升级路径

| 从 | 到 | 说明 |
|----|-----|------|
| 2 Agent | 3 Agent | 新增 military.py |
| 无 Soul | Soul 系统 | 新增 soul/ 目录 + soul.py |
| 无 Memory | Memory 系统 | 新增 memories 表 + memory.py |
| 无自学习 | 基础自学习 | 新增 learning.py（简单统计） |
| 文本星图 | Three.js | 新增 visualization/ 目录 |
| SQLite | SQLite/MongoDB | 抽象 Database 接口 |
| 无 Redis | Redis | 新增缓存层 |
