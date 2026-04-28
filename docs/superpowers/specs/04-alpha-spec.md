# Alpha Spec — "能打仗的游戏"

**Goal:** 完整的 PvP 战斗系统、联盟、PvE。验证核心假设：PvP 战斗是否有趣？

**Prerequisite:** C2 已完成且核心问题得到肯定回答

**Time Estimate:** 3-4 weeks

**Core Question:** PvP 战斗是否有趣？

---

## 1. 新增功能清单

### 1.1 必须实现（Alpha）

- [ ] **战斗引擎** — 回合制战斗结算，包含攻击、防御、护盾、伤害计算
- [ ] **PvP 攻击** — 玩家可以攻击其他玩家的基地
- [ ] **PvE 探索** — NPC 海盗、废弃空间站等可攻击目标
- [ ] **战斗实时推送** — 战斗进行中每轮结果 SSE 推送
- [ ] **战报系统** — 详细的战斗报告（损失、掠夺、经验）
- [ ] **舰队 AI** — Military Agent 可以自动制定出征策略
- [ ] **联盟系统（基础版）** — 创建/加入联盟，共享联盟频道
- [ ] **Diplomatic Agent** — 联盟管理、外交沟通
- [ ] **A2A 通信（基础版）** — 跨玩家 Agent 消息传递
- [ ] **排行榜** — 玩家战力、资源、击杀排名
- [ ] **完整反作弊** — 速率限制、异常检测、审计日志增强

### 1.2 明确不做（Alpha）

- [ ] 赛季系统
- [ ] 高级联盟功能（联盟战、联盟科技）
- [ ] 完整 Telemetry Agent（挫败感检测、行为画像）
- [ ] Soul 自动演化
- [ ] 多 Agent 分布式部署

---

## 2. 战斗系统

### 2.1 战斗参数

```python
SHIP_STATS = {
    "fighter": {
        "attack": 50,
        "defense": 10,
        "shield": 25,
        "hull": 100,
        "speed": 12500,
        "cargo": 50,
        "rapidfire": {"fighter": 1, "cruiser": 0, "battleship": 0}
    },
    "cruiser": {
        "attack": 400,
        "defense": 100,
        "shield": 200,
        "hull": 800,
        "speed": 15000,
        "cargo": 800,
        "rapidfire": {"fighter": 6, "cruiser": 1, "battleship": 0}
    },
    "battleship": {
        "attack": 2000,
        "defense": 600,
        "shield": 1000,
        "hull": 3500,
        "speed": 10000,
        "cargo": 1500,
        "rapidfire": {"fighter": 8, "cruiser": 4, "battleship": 1}
    },
}

DEFENSE_STATS = {
    "rocket_launcher": {"attack": 80, "defense": 20, "shield": 20},
    "light_laser": {"attack": 100, "defense": 25, "shield": 100},
    "heavy_laser": {"attack": 250, "defense": 100, "shield": 200},
    "ion_cannon": {"attack": 500, "defense": 200, "shield": 500},
}
```

### 2.2 战斗引擎（回合制）

```python
class BattleEngine:
    """回合制战斗引擎"""
    
    async def simulate_battle(self, attacker_fleet, defender_base) -> BattleResult:
        rounds = []
        
        for round_num in range(1, 7):  # 最多 6 轮
            # 每轮：攻击方先攻击，然后防守方反击
            attacker_damage = self.calculate_damage(attacker_fleet, defender_base)
            defender_losses = self.apply_damage(defender_base, attacker_damage)
            
            if defender_base.is_destroyed():
                rounds.append(BattleRound(round_num, attacker_damage, defender_losses, "attacker_wins"))
                break
            
            defender_damage = self.calculate_damage(defender_base, attacker_fleet)
            attacker_losses = self.apply_damage(attacker_fleet, defender_damage)
            
            if attacker_fleet.is_destroyed():
                rounds.append(BattleRound(round_num, attacker_damage, defender_losses, "defender_wins"))
                break
            
            rounds.append(BattleRound(round_num, attacker_damage, defender_losses, "ongoing"))
        
        # 计算战利品
        loot = self.calculate_loot(attacker_fleet, defender_base) if attacker_fleet.survived() else {}
        
        return BattleResult(
            winner="attacker" if attacker_fleet.survived() else "defender",
            rounds=rounds,
            attacker_losses=attacker_fleet.get_losses(),
            defender_losses=defender_base.get_losses(),
            loot=loot
        )
```

### 2.3 战斗实时推送

```python
# 战斗进行中，每轮结果推送给双方玩家
async def broadcast_battle_round(battle_id: str, round_result: BattleRound):
    event = {
        "type": "battle_round",
        "battle_id": battle_id,
        "round": round_result.number,
        "attacker_damage": round_result.attacker_damage,
        "defender_damage": round_result.defender_damage,
        "attacker_losses": round_result.attacker_losses,
        "defender_losses": round_result.defender_losses,
        "status": round_result.status
    }
    
    # 推送给攻击方
    await publish_event(battle.attacker_id, event)
    # 推送给防守方
    await publish_event(battle.defender_id, event)
```

### 2.4 战报

```
🎯 BATTLE REPORT — Attack on [10, 20, 5]

Outcome: VICTORY ✅
Rounds: 3

ATTACKER LOSSES:
• Fighter: 5 destroyed (started with 20)
• Cruiser: 0 destroyed (started with 3)

DEFENDER LOSSES:
• Fighter: 12 destroyed
• Rocket Launcher: 3 destroyed
• Metal Mine L3: DAMAGED (production -20%)

LOOT:
• Metal: 8,500
• Crystal: 3,200
• Deuterium: 1,100

DEBRIS FIELD:
• Metal: 15,000 (recoverable with recycler)

Fleet returning. ETA: 12 minutes.
```

---

## 3. 舰队 AI

### 3.1 Military Agent 自动策略

```python
class FleetStrategy:
    """Military Agent 的出征决策"""
    
    async def should_attack(self, target, fleet) -> Tuple[bool, str]:
        # 1. 获取目标情报
        intel = await self.get_target_intel(target)
        
        # 2. 战力对比
        my_strength = self.calculate_fleet_strength(fleet)
        enemy_strength = intel.estimated_defense_strength
        
        if my_strength < enemy_strength * 0.5:
            return False, "Enemy too strong. Recommend recon or reinforce."
        
        if my_strength < enemy_strength * 0.8:
            return False, "Risky engagement. 60% chance of heavy losses."
        
        return True, f"Favorable odds. Estimated win rate: {self.estimate_win_rate(my_strength, enemy_strength)}%"
    
    async def recommend_fleet_composition(self, mission: str, target) -> dict:
        if mission == "attack":
            return {
                "fighter": max(10, target.estimated_fighters * 1.5),
                "cruiser": max(2, target.estimated_cruisers * 1.2),
            }
        elif mission == "scout":
            return {"fighter": 1}  # 最小代价侦察
        elif mission == "transport":
            return {
                "fighter": 5,  # 护航
                "cruiser": 2,
            }
```

### 3.2 出征建议

```
用户: /game: should I attack [10, 20, 5]?

Military (Commander Kael):
"Kael here. What's the target?

INTEL SUMMARY:
• Target: Player 'Viper' at [10,20,5]
• Estimated defense: 15 fighters, 2 cruisers, 8 rocket launchers
• Last scout: 2 hours ago

FORCE COMPARISON:
• Your fleet: 20 fighters, 3 cruisers
• Enemy fleet: ~15 fighters, ~2 cruisers
• Win probability: 72%

RECOMMENDATION:
Lock and load. That's a good target.

But first — want me to send a scout to confirm?"
```

---

## 4. 联盟系统（基础版）

### 4.1 数据模型

```python
class Alliance:
    alliance_id: str
    name: str
    tag: str  # 3-letter tag
    founder_id: str
    created_at: datetime
    member_ids: List[str]
    description: str

class AllianceApplication:
    application_id: str
    alliance_id: str
    player_id: str
    message: str
    status: str  # "pending", "accepted", "rejected"
```

### 4.2 API

```
POST /api/v1/alliance/create
POST /api/v1/alliance/join
POST /api/v1/alliance/leave
GET /api/v1/alliance/members
POST /api/v1/alliance/kick
GET /api/v1/alliance/applications
POST /api/v1/alliance/application/respond
```

### 4.3 联盟频道

```
game:alliance:{alliance_id}  → Redis pub/sub 频道

事件类型:
- member_joined
- member_left
- member_attacked (盟友被攻击时通知)
- alliance_message
```

---

## 5. Diplomatic Agent

### 5.1 Role

```
You are Ambassador Seraph, the diplomatic advisor.

Your tasks:
- Manage alliance memberships
- Communicate with other players' Agents
- Negotiate treaties and trade agreements
- Monitor alliance intelligence

Personality: Diplomatic, eloquent, cautious. You prefer words over weapons.
```

### 5.2 A2A 通信（基础版）

```python
# 跨玩家 Agent 消息传递
class A2AMessage:
    message_id: str
    from_player_id: str
    to_player_id: str
    from_agent: str  # "diplomatic"
    to_agent: str    # "diplomatic"
    message_type: str  # "greeting", "alliance_invite", "trade_offer", "warning"
    content: str
    timestamp: datetime

# 通过游戏服务器转发
async def send_a2a_message(from_player, to_player, message):
    await db.insert_a2a_message(message)
    await notify_player(to_player, f"Message from {from_player}'s Ambassador")
```

---

## 6. 反作弊增强

### 6.1 速率限制

```python
RATE_LIMITS = {
    "attack": {"max": 10, "window": 3600},      # 每小时最多 10 次攻击
    "scout": {"max": 30, "window": 3600},
    "build": {"max": 60, "window": 3600},
    "fleet_dispatch": {"max": 20, "window": 3600},
}
```

### 6.2 异常检测

```python
ANOMALY_RULES = [
    # 攻击频率异常
    ("attacks_per_hour > 20", "suspicious_attack_frequency"),
    # 资源增长异常
    ("resource_growth > expected_max * 2", "suspicious_resource_growth"),
    # 建筑升级速度异常
    ("building_upgrade_time < expected_min", "suspicious_building_speed"),
]
```

---

## 7. Definition of Done

- [ ] 战斗引擎能正确结算攻防伤害
- [ ] PvP 攻击可以正常发起和结算
- [ ] 战斗过程中每轮结果实时推送给双方
- [ ] 战报详细记录损失和战利品
- [ ] Military Agent 能提供出征建议
- [ ] 联盟可以创建、加入、离开
- [ ] 联盟成员被攻击时其他成员收到通知
- [ ] Diplomatic Agent 能发送/接收跨玩家消息
- [ ] 排行榜显示战力、资源、击杀排名
- [ ] 速率限制和异常检测生效
- [ ] 单元测试覆盖率 ≥ 80%

---

## 8. 升级路径

| 从 | 到 | 说明 |
|----|-----|------|
| 无战斗 | 完整战斗引擎 | 新增 battle_engine.py |
| 无 PvP | PvP 攻击 | 新增 PvP 攻击 API |
| 3 Agent | 4 Agent | 新增 diplomatic.py |
| 无联盟 | 基础联盟 | 新增 alliance API + 数据模型 |
| 无 A2A | 基础 A2A | 新增 A2A 消息传递 |
| 基础反作弊 | 完整反作弊 | 增强速率限制 + 异常检测 |
| 无排行榜 | 排行榜 | 新增 leaderboard API |
