# 设计收敛分析：从发散到务实

**Date:** 2026-04-28
**Purpose:** 基于行业最佳实践，识别当前设计中的过度工程化风险，提出收敛方案

---

## 1. 参考的行业观点

### 1.1 Anthropic — "Building Effective Agents"

> https://www.anthropic.com/engineering/building-effective-agents

**核心主张：**

- **最简单方案优先**："finding the simplest solution possible, and only increasing complexity when needed"
- **避免复杂框架**："extra layers of abstraction that can obscure the underlying prompts and responses, making them harder to debug"
- **直接用 LLM API**："many patterns can be implemented in a few lines of code"
- **成功不等于复杂**："Success in the LLM space isn't about building the most sophisticated system. It's about building the right system for your needs"

**推荐模式：**

| 模式 | 适用场景 | 复杂度 |
|------|---------|--------|
| Prompt Chaining | 顺序步骤，可编程校验 | 最低 |
| Routing | 输入分类，分发给不同 handler | 低 |
| Parallelization | 独立子任务并行 | 低 |
| Orchestrator-Workers | 中心 LLM 动态委派子任务 | 中 |
| Evaluator-Optimizer | 生成-评估循环 | 中 |
| **Agent** (动态决策) | 开放式问题，步骤不可预测 | **最高** |

**关键警告：**
- "agentic systems often trade latency and cost for better task performance"
- "potential for compounding errors"
- "tempting to add complexity when a simpler setup would suffice"

### 1.2 OpenAI — Agent Cookbook

> https://cookbook.openai.com/articles/building_agents

**核心主张：**

- 从单一 LLM call + retrieval + in-context examples 开始
- 工具设计（ACI）比 prompt 设计更重要
- 在沙盒环境中充分测试后再释放自主性

### 1.3 Paul Graham — "Do Things That Don't Scale"

> https://www.paulgraham.com/ds.html

**核心主张：**

- "startups take off because the founders make them take off"
- "Your first users should feel that signing up with you was one of the best choices they ever made"
- "Over-engaging with early users is not just permissible... it's necessary"
- "Launch fast with a quantum of utility, then improve based on observation"
- "keep a fire contained at first to get it really hot before adding more logs"
- "how happy you made those users" > "how many there were"

---

## 2. 当前设计的逐项审视

### 2.1 过度工程化风险（高）

| 设计点 | 当前方案 | 风险 | 收敛方向 |
|--------|---------|------|---------|
| **Agent 框架** | CrewAI 多 Agent 编排 | Anthropic 明确警告框架抽象层会隐藏 prompts，增加调试难度。CrewAI 的 memory、planning、delegation 对 MVP 过重 | MVP 用单 Agent + 工具调用（Function Calling）。C1 再引入多 Agent |
| **多 Agent 角色** | Commander + Economy + Military + Diplomatic | 4 个 Agent 意味着 4 套 prompt、4 套记忆、4 套编排逻辑。MVP 阶段用户量可能只有 1-5 人 | MVP 只有 1 个 Agent（Commander），经济/军事操作通过不同 tools 区分。C1 拆分 Economy |
| **Soul & Memory 自学习** | 完整的模式发现 → 规则生成 → 置信度评估 → 用户验证闭环 | 极其复杂的闭环系统。MVP 需要验证的是"用户是否愿意用 Agent 玩游戏"，不是"Agent 能否自动学习" | MVP Soul 是纯静态 JSON 配置文件。Memory 是简单的偏好文件。自学习放到 C2 |
| **Telemetry Agent** | Hook 架构 + 模式分析 + 挫败感检测 + 行为画像 + 4 层报告 | 一个完整的监控子系统。Anthropic 说 "start simple" | MVP 只有简单的操作日志（文本文件）。Telemetry Agent 放到 C1 |
| **安全认证** | API Key + Ed25519 签名 + 时间戳 + Nonce + 短期 Token | 5 层安全对"5 个用户的 MVP"是过度设计 | MVP 只用 API Key + HTTPS。签名放到 C1 |
| **数据库** | MongoDB + Redis | 需要运维两个服务。MVP 阶段 SQLite（文件）完全够用 | MVP 用 SQLite。C1 根据用户量决定是否引入 MongoDB/Redis |
| **星图可视化** | Three.js 3D | 需要本地 HTTP 服务 + 浏览器。MVP 的核心问题是"游戏能不能玩"不是"星图好不好看" | MVP 用纯文本/ASCII 星图。C1 用简单 HTML Canvas。Three.js 放到 C2 |

### 2.2 合理设计（保持）

| 设计点 | 评价 |
|--------|------|
| **服务器零信任** | 核心原则，无论 MVP 还是生产都必须坚持 |
| **HTTP API + 事件流** | 合理的客户端-服务器通信模式，MVP 可简化实现但架构方向正确 |
| **Human-in-Loop** | 游戏场景的核心需求，但 MVP 可以只做最简单的确认拦截 |
| **领域插件抽象** | 长期价值正确，但 MVP 可以先写死 SLG 逻辑，C1 再抽象 |
| **A2A 标记为 MVP+** | 正确，跨玩家通信不是 MVP 必须 |

### 2.3 缺失的关键设计（补充）

| 缺失点 | 说明 | 优先级 |
|--------|------|--------|
| **快速反馈循环** | 当前设计没有强调"快速部署 → 用户反馈 → 快速调整"的闭环。Paul Graham 说这是最核心的 | 高 |
| **单用户深度体验** | 设计假设了多用户、联盟战等场景，但没有回答"单个用户能不能获得完整乐趣" | 高 |
| **失败快速检测** | 如果用户玩了 5 分钟就流失，当前设计没有机制快速发现原因 | 中 |
| **成本意识** | LLM API 调用是持续成本，当前设计没有 token 预算控制、模型降级策略 | 中 |

---

## 3. 收敛原则

基于以上分析，确立以下收敛原则：

### Principle 1: Single-Agent First
> Anthropic: "start with optimizing single LLM calls"

MVP 只有一个 Agent。所有经济/军事/外交操作都通过 tool calling 完成。Agent 的 role prompt 描述它是一个"全能参谋长"，而不是只负责决策路由。

### Principle 2: Static Before Dynamic
> Anthropic: "finding the simplest solution possible"

所有"自学习"、"自适应"、"动态调整"的功能都推迟。MVP 的配置都是静态文件，人可以手动编辑。只有验证了用户价值后，才引入自动化。

### Principle 3: SQLite Before MongoDB
> Paul Graham: "keep a fire contained"

数据层从最简单开始。SQLite 是文件型数据库，零运维，完全满足 MVP 需求。只有当数据量或并发超过 SQLite 极限时，才迁移到 MongoDB。

### Principle 4: Text Before Visual
> "a quantum of utility"

MVP 的所有交互都是文本。星图用 ASCII 或文本列表。视觉效果是"锦上添花"不是"雪中送炭"。

### Principle 5: Log Before Telemetry
> "over-engaging with early users is necessary"

MVP 不建 Telemetry 系统。开发者直接看日志文件，直接与早期用户沟通获取反馈。Telemetry Agent 是"规模化后的工具"不是"起步时的必需品"。

### Principle 6: API Key Before Signature
> "start narrow, expand later"

安全从最简单开始。HTTPS + API Key 已经能防止大部分问题。签名验证是"锦上添花"不是 MVP 阻塞项。

---

## 4. 收敛后的架构变化

### MVP 收敛后架构

```
用户 (Claude Code)
  │
  └── /game: build metal mine
       │
       ▼
  ┌──────────────────────────┐
  │  MCP Server (simple)     │
  │  - 解析 /game 前缀        │
  │  - 调用 Starfleet Agent   │
  └──────────────────────────┘
       │
       ▼
  ┌──────────────────────────┐
  │  Starfleet Agent (single)│
  │  - LLM API call          │
  │  - Static Soul (prompt)  │
  │  - Static Memory (prefs) │
  │  - Tool: build_ship      │
  │  - Tool: upgrade_building│
  │  - Tool: dispatch_fleet  │
  │  - Tool: get_status      │
  │  - Tool: get_starmap_text│
  └──────────────────────────┘
       │
       ▼
  ┌──────────────────────────┐
  │  HTTP Client             │
  │  X-API-Key header        │
  └──────────────────────────┘
       │
       ▼
  ┌──────────────────────────┐
  │  Game Server (FastAPI)   │
  │  - SQLite database       │
  │  - In-memory event queue │
  │  - Simple tick scheduler │
  │  - Zero-trust validation │
  └──────────────────────────┘
```

**关键变化：**
- 4 个 Agent → 1 个 Agent
- MongoDB + Redis → SQLite + 内存队列
- Ed25519 签名 → API Key only
- Telemetry Agent → 简单文本日志
- Three.js 星图 → 文本星图
- Soul 自学习 → 静态 JSON
- Memory 系统 → 简单的 preferences.json

---

## 5. 阶段定义

| 阶段 | 目标 | 核心问题 | 时间估计 |
|------|------|---------|---------|
| **MVP** | 能玩的游戏 | 用户是否愿意用自然语言玩 SLG？ | 2-3 周 |
| **C1** | 能自动的游戏 | 自动化是否减少了用户的重复操作？ | 2-3 周 |
| **C2** | 有性格的游戏 | Agent 的个性是否增强了沉浸感？ | 2-3 周 |
| **Alpha** | 能打仗的游戏 | PvP 战斗是否有趣？ | 3-4 周 |
| **Beta** | 完整的游戏 | 系统是否稳定到可以对外开放？ | 3-4 周 |

每个阶段都必须回答一个核心问题。如果核心问题得不到肯定答案，不要进入下一阶段。

---

## 6. 决策记录

| 决策 | 原设计 | 收敛后 | 理由 |
|------|--------|--------|------|
| Agent 数量 | 4 个 (C/E/M/D) | 1 个 | Anthropic: "start with single LLM calls" |
| Agent 框架 | CrewAI | 直接用 OpenAI API + function calling | Anthropic: "avoid complex frameworks" |
| 数据库 | MongoDB | SQLite | 零运维，MVP 够用 |
| 事件系统 | Redis Pub/Sub | 内存队列 + 轮询 | 简化架构 |
| 认证 | 3 层 (API Key + 签名 + Token) | API Key + HTTPS | 够用原则 |
| Soul | 动态可演化 | 静态 JSON | Static Before Dynamic |
| Memory | 结构化数据库 + 自学习 | 简单 preferences.json | Static Before Dynamic |
| Telemetry | 完整 Hook 系统 | 文本日志 | Log Before Telemetry |
| 星图 | Three.js 3D | 文本/ASCII | Text Before Visual |
| 反作弊 | 完整审计 + 速率限制 + 异常检测 | 服务器零信任 + 基础验证 | 核心原则保留，外围简化 |
| A2A | MVP+ 预留 | C2 之后考虑 | 跨玩家不是 MVP 需求 |
