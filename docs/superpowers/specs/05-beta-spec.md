# Beta Spec — "完整的游戏"

**Goal:** 系统稳定到可以对外开放，支持规模化运营。验证核心假设：系统是否稳定到可以对外开放？

**Prerequisite:** Alpha 已完成且核心问题得到肯定回答

**Time Estimate:** 3-4 weeks

**Core Question:** 系统是否稳定到可以对外开放？

---

## 1. 新增功能清单

### 1.1 必须实现（Beta）

- [ ] **性能优化** — 数据库索引、缓存策略、连接池
- [ ] **完整 Telemetry Agent** — 挫败感检测、用户行为画像、深度分析
- [ ] **Soul 自动演化** — 根据用户反馈自动微调 personality
- [ ] **高级 Memory 整理** — 定期归档、模式合并
- [ ] **赛季系统** — 定期重置、赛季奖励、排行榜刷新
- [ ] **高级联盟功能** — 联盟科技、联盟仓库、联盟战
- [ ] **多 Agent 分布式部署** — Agent 可独立部署、负载均衡
- [ ] **完整 A2A** — 标准化的 Agent 间通信协议
- [ ] **管理后台** — 运营数据、玩家管理、系统配置
- [ ] **灾难恢复** — 数据备份、故障转移

### 1.2 明确不做（Beta）

- [ ] 商业化功能（付费、订阅）
- [ ] 多语言支持
- [ ] 移动端适配

---

## 2. 完整 Telemetry Agent

### 2.1 挫败感检测

```python
class FrustrationDetector:
    """检测用户是否对 Agent 感到挫败"""
    
    def detect(self, session_events: List[Event]) -> FrustrationLevel:
        score = 0
        
        # 信号 1: 短时间内多次纠正
        corrections = [e for e in session_events if e.type == "user_correction"]
        if len(corrections) >= 3:
            score += len(corrections) * 2
        
        # 信号 2: 使用负面词汇
        negative_words = ["不对", "错了", "别", "停止", "不要", "烦", "笨"]
        for event in session_events:
            if event.type == "user_message":
                for word in negative_words:
                    if word in event.content:
                        score += 3
        
        # 信号 3: 连续拒绝自动决策
        rejections = [e for e in session_events if e.type == "auto_rejected"]
        if len(rejections) >= 2:
            score += len(rejections) * 2
        
        # 信号 4: 退出前无完成操作
        last_events = session_events[-5:]
        if all(e.type != "tool_success" for e in last_events):
            score += 5
        
        if score >= 15:
            return FrustrationLevel.SEVERE
        elif score >= 8:
            return FrustrationLevel.MODERATE
        elif score >= 3:
            return FrustrationLevel.MILD
        else:
            return FrustrationLevel.NONE
```

### 2.2 用户行为画像

```python
class UserBehaviorProfile:
    """长期用户行为分析"""
    
    player_id: str
    
    # 交互习惯
    avg_session_duration: timedelta
    peak_activity_hours: List[int]
    preferred_command_patterns: List[str]
    
    # 决策风格
    autonomy_acceptance_rate: float
    risk_tolerance: str  # "conservative", "balanced", "aggressive"
    
    # 成长轨迹
    command_complexity_trend: str  # "increasing", "stable", "decreasing"
    autonomy_trust_trend: str
    
    # 痛点
    recurring_issues: List[dict]
    frustration_history: List[datetime]
    
    async def generate(self) -> dict:
        # 基于 30 天数据生成画像
        pass
```

### 2.3 深度分析报告（周报）

```
🎯 WEEKLY INSIGHTS — Week of 2026-06-01

[ENGAGEMENT]
• Active days: 5/7
• Avg sessions/day: 2.3
• Peak time: 20:00-22:00
• Session duration trend: ↑ 15% vs last week

[AGENT PERFORMANCE]
• Intent accuracy: 89% (↑ 3%)
• Tool success rate: 97%
• Auto-acceptance rate: 78% (↑ 8%)
• User correction rate: 5.2% (↓ 2.1%)

[BEHAVIOR EVOLUTION]
• Command complexity: INCREASING
  - Week 1: "upgrade metal mine"
  - Week 4: "upgrade metal mine if I have enough, otherwise build fighters"
• Trust growth: STEADY
  - Auto-acceptance: 65% → 82% over 4 weeks

[IDENTIFIED PATTERNS]
• Always upgrades metal mine when metal > 8,000 (92% confidence)
• Rejects attack suggestions on weekends (100%)
• Prefers data-heavy reports from Economy Agent

[RECOMMENDATIONS FOR AGENT]
1. Reduce Military Agent aggressiveness on weekends
2. Economy Agent can increase data density in reports
3. Consider suggesting shipyard upgrade (user hasn't upgraded in 2 weeks)

[ANOMALIES]
• Unusually high correction rate on Wednesday (18%)
  → Investigate: 3/5 corrections were about fleet composition
```

---

## 3. Soul 自动演化

### 3.1 演化触发条件

```python
# 当 Memory 中积累足够反馈时，生成 Soul 更新提案

async def check_soul_evolution(agent_role: str, player_id: str) -> SoulUpdateProposal | None:
    memories = await get_memories(player_id, category="communication_style", days=30)
    
    # 统计反馈模式
    feedback_stats = analyze_feedback(memories)
    
    proposals = []
    
    # 如果用户多次要求简洁
    if feedback_stats["brevity_requests"] >= 5:
        proposals.append(SoulUpdateProposal(
            field="communication_style",
            current="Detailed reports with full analysis",
            proposed="Concise summaries with key points only",
            confidence=min(feedback_stats["brevity_requests"] / 10, 0.9),
            supporting_evidence=memories[:5]
        ))
    
    # 如果用户总是拒绝激进建议
    if feedback_stats["aggressive_rejections"] >= 5:
        proposals.append(SoulUpdateProposal(
            field="decision_tendency",
            current="aggressive",
            proposed="balanced",
            confidence=min(feedback_stats["aggressive_rejections"] / 10, 0.9),
            supporting_evidence=memories[:5]
        ))
    
    return proposals[0] if proposals else None
```

### 3.2 用户确认

```
Agent: "I've been analyzing our interactions over the past month.

I've noticed you often ask me to 'keep it short' (7 times).
Also, you've rejected my aggressive attack suggestions 6 times.

I have two proposed adjustments to my personality:

1. Communication style: Switch to concise summaries
2. Decision tendency: Tone down from aggressive to balanced

These changes would better match your preferences.

Accept? [Y/n/customize]"
```

---

## 4. 赛季系统

### 4.1 赛季周期

```python
SEASON_CONFIG = {
    "duration_days": 90,
    "break_days": 7,
    "reset_keep": ["player_id", "username", "alliance_history"],
    "reset_clear": ["bases", "fleets", "resources", "buildings", "technologies"],
    "rewards": {
        "top_10": {"title": "Galactic Emperor", "badge": "👑"},
        "top_100": {"title": "Fleet Admiral", "badge": "⭐"},
        "top_1000": {"title": "Commander", "badge": "🎖️"},
    }
}
```

### 4.2 赛季事件

```
🎉 SEASON 2 STARTED!

Duration: 90 days
Ends: 2026-09-01

REWARDS:
• #1: Galactic Emperor title + exclusive skin
• Top 10: Fleet Admiral title
• Top 100: Commander title

NEW THIS SEASON:
• Alliance Wars enabled
• New ship type: Destroyer
• Map expanded to 500 systems

Good luck, Commander!
```

---

## 5. 多 Agent 分布式部署

### 5.1 架构

```
Load Balancer
    │
    ├──→ Agent Worker 1 (Commander)
    ├──→ Agent Worker 2 (Economy)
    ├──→ Agent Worker 3 (Military)
    └──→ Agent Worker 4 (Diplomatic)

Shared State:
    └── Redis (session state, shared memory)
```

### 5.2 通信

```python
# Agent 间通过 Redis 通信
async def send_agent_message(from_role: str, to_role: str, message: dict):
    await redis.publish(f"agent:{to_role}", json.dumps({
        "from": from_role,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    }))
```

---

## 6. 管理后台

### 6.1 功能

```
/admin/dashboard
  ├── Player Stats
  │   ├── Total players
  │   ├── Active players (DAU/MAU)
  │   ├── Retention rates
  │   └── Revenue (future)
  ├── System Health
  │   ├── API response times
  │   ├── Error rates
  │   ├── Database connections
  │   └── Redis memory usage
  ├── Agent Performance
  │   ├── Intent accuracy across all players
  │   ├── Tool success rates
  │   ├── LLM token consumption
  │   └── Cost per session
  └── Moderation
      ├── Reported players
      ├── Anomaly alerts
      └── Ban/unban players
```

---

## 7. Definition of Done

- [ ] 系统能支持 1000+ 并发玩家
- [ ] Telemetry Agent 能检测用户挫败感并实时调整
- [ ] Soul 能根据用户反馈生成演化提案
- [ ] 赛季系统能正常开始/结束/重置
- [ ] 联盟科技、联盟仓库功能可用
- [ ] Agent 可分布式部署
- [ ] 管理后台能查看运营数据
- [ ] 数据备份策略生效
- [ ] 故障转移机制可用
- [ ] 完整的性能测试报告

---

## 8. 升级路径

| 从 | 到 | 说明 |
|----|-----|------|
| 基础 Telemetry | 完整 Telemetry | 新增挫败感检测、行为画像 |
| 静态 Soul | 可演化 Soul | 新增 soul_evolution.py |
| 简单 Memory | 高级 Memory | 新增归档、合并功能 |
| 无赛季 | 赛季系统 | 新增 season/ 模块 |
| 基础联盟 | 高级联盟 | 新增联盟科技、仓库 |
| 单进程 Agent | 分布式 Agent | 新增 worker/ 目录 |
| 无管理后台 | 管理后台 | 新增 admin/ 模块 |
