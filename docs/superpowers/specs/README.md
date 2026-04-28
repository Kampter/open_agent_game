# Starfleet SLG Game Agent — Spec Documents

## 文档列表

| 文档 | 内容 | 阶段 |
|------|------|------|
| [00-convergence-analysis.md](00-convergence-analysis.md) | 设计收敛分析——基于 Anthropic/OpenAI/Paul Graham 的最佳实践，识别过度工程化风险 | — |
| [01-mvp-spec.md](01-mvp-spec.md) | MVP — "能玩的游戏"：单 Agent、SQLite、API Key、文本交互 | MVP (2-3 周) |
| [02-c1-spec.md](02-c1-spec.md) | C1 — "能自动的游戏"：Economy Agent、Autonomy Engine、SSE、签名、Telemetry 基础 | C1 (2-3 周) |
| [03-c2-spec.md](03-c2-spec.md) | C2 — "有性格的游戏"：3 Agent + Soul + Memory + 自学习 + Three.js | C2 (2-3 周) |
| [04-alpha-spec.md](04-alpha-spec.md) | Alpha — "能打仗的游戏"：战斗引擎、PvP、联盟、Diplomatic Agent、A2A | Alpha (3-4 周) |
| [05-beta-spec.md](05-beta-spec.md) | Beta — "完整的游戏"：性能优化、完整 Telemetry、Soul 演化、赛季、分布式 | Beta (3-4 周) |

## 阶段总览

```
MVP ──→ C1 ──→ C2 ──→ Alpha ──→ Beta
 2-3w    2-3w    2-3w     3-4w      3-4w

核心问题:
• MVP:   用户是否愿意用自然语言玩 SLG?
• C1:    自动化是否减少了重复操作?
• C2:    Agent 个性是否增强了沉浸感?
• Alpha: PvP 战斗是否有趣?
• Beta:  系统是否稳定到可以对外开放?

每个阶段必须回答核心问题后才能进入下一阶段。
```

## 关键收敛决策

基于 [00-convergence-analysis.md](00-convergence-analysis.md)：

| 设计点 | 原方案 | 收敛后 |
|--------|--------|--------|
| Agent 框架 | CrewAI | 直接用 OpenAI API + function calling |
| Agent 数量 (MVP) | 4 个 | 1 个 |
| 数据库 (MVP) | MongoDB | SQLite |
| 事件系统 (MVP) | Redis | 内存队列 |
| 认证 (MVP) | 3 层 | API Key |
| Soul (MVP) | 动态可演化 | 静态 JSON |
| Memory (MVP) | 结构化 + 自学习 | 简单 preferences.json |
| Telemetry (MVP) | 完整 Hook 系统 | 文本日志 |
| 星图 (MVP) | Three.js 3D | 文本/ASCII |

## 技术栈演进

| 层级 | MVP | C1 | C2 | Alpha | Beta |
|------|-----|-----|-----|-------|------|
| Agent | OpenAI API (单 Agent) | OpenAI API (2 Agent) | OpenAI API (3 Agent + Soul) | 3 Agent + Diplomatic | 分布式 |
| DB | SQLite | SQLite | SQLite/MongoDB | MongoDB | MongoDB |
| Cache | 无 | 无 | Redis | Redis | Redis |
| Events | 内存队列 | Redis | Redis | Redis | Redis |
| Auth | API Key | API Key + 签名 | API Key + 签名 | API Key + 签名 | API Key + 签名 |
| Telemetry | 文本日志 | SQLite 基础 | SQLite 增强 | 增强 | 完整 |
| 可视化 | 文本 | 文本 | Three.js 简化 | Three.js 完整 | Three.js 完整 |

## 开发规范

- **Python 包管理**: uv
- **版本控制**: git + worktree（每个功能独立工作树）
- **开发方法**: TDD（红-绿-重构）
- **测试**: pytest + pytest-asyncio
- **代码质量**: ruff + mypy
- **覆盖率**: ≥ 80%
