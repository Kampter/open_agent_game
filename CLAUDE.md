# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Starfleet is a CLI space SLG with a FastAPI game server, an MCP server for external tool integration, and an optional OpenAI-powered agent. The stack is Python 3.11+ with FastAPI, SQLite, Pydantic, and `uv`.

**Architecture: three-layer HTTP separation**

1. **Server** (`src/starfleet/server/`): FastAPI app with SQLite persistence.
2. **Client** (`src/starfleet/client/`): `httpx.AsyncClient` wrapper that calls the REST API.
3. **MCP** (`src/starfleet/mcp_server.py`): Exposes raw HTTP tools to Claude Code (host-side reasoning). No internal LLM.

The MCP server does **not** embed an LLM. Claude Code handles all reasoning; MCP only exposes tools.

## Common Commands

```bash
# Development Server
uv run fastapi dev src/starfleet/server/main.py

# Tests (all require PYTHONPATH=src)
PYTHONPATH=src uv run pytest tests/ -v
PYTHONPATH=src uv run pytest tests/test_base.py -v
PYTHONPATH=src uv run pytest tests/test_base.py::test_register_creates_base -v

# Lint and Type Check
uv run ruff check src/ tests/
uv run ruff format src/ tests/
uv run mypy src/

# MCP Server
uv run python -m starfleet.mcp_server

# Harness Evaluation (requires ANTHROPIC_API_KEY)
PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py -v
```

## MCP Tool Design Rules (Harness)

Every MCP tool must follow this description template. The `description` field is the **only signal** LLMs use for routing.

```
[Function overview: what this tool does]

Use this when:
- [trigger condition 1]
- [trigger condition 2]

Do NOT use this when:
- [routing to another tool]
- [irrelevant input type]

This will fail if:
- [error condition 1] (error: "...")
- [error condition 2] (error: "...")

Parameters:
  param_name: [description with constraints]
```

**Checklist for every new tool:**
- [ ] Description contains `Use this when`
- [ ] Description contains `Do NOT use this when`
- [ ] Description documents failure modes
- [ ] All parameters have `description` with constraints (enum > string)
- [ ] Tool name: `starfleet_` prefix, snake_case, <= 64 chars (MCP SEP-986)
- [ ] Error response: `Error: type\nMessage: detail\nSuggestion: fix` (LLM self-correction)

**Tool naming convention:**
- `starfleet_<verb>_<noun>` for actions (e.g., `starfleet_upgrade_building`)
- `starfleet_get_<resource>` for queries (e.g., `starfleet_get_base_status`)
- `starfleet_register` for onboarding

## Development Workflow

All feature work follows this sequence:

```
1. Enter worktree (EnterWorktree tool) — isolated branch per feature
2. Read design doc (docs/superpowers/specs/) — do not implement without spec
3. TDD cycle per Task:
   a. Write failing test
   b. Run test → confirm FAIL
   c. Implement minimal code
   d. Run test → confirm PASS
   e. Commit
4. Full test suite: PYTHONPATH=src uv run pytest tests/ -v
5. Lint: uv run ruff check src/ tests/ && uv run ruff format src/ tests/
6. Type check: uv run mypy src/
7. Harness check (if tool changes): tests/harness/test_tool_selection.py
8. Code review: superpowers:requesting-code-review skill
9. Finish branch: superpowers:finishing-a-development-branch skill
10. PR → review → merge
```

**Commit message format:** `type(scope): description`
- `feat`: new feature
- `fix`: bug fix
- `refactor`: no behavior change
- `test`: test-only changes
- `docs`: documentation
- `chore`: tooling, deps, config

Example: `feat(mcp): add register_player tool with auto key persistence`

## Testing Strategy

Three layers, all required:

| Layer | Scope | Command | When |
|-------|-------|---------|------|
| **Unit** | Single function/class | `pytest tests/test_*.py` | Every commit |
| **Harness** | LLM tool selection accuracy | `pytest tests/harness/` | When tool descriptions change |
| **Integration** | Full HTTP round-trip | `pytest tests/test_*` with ASGI transport | Before PR |

**Harness evaluation:** Static checks run on every test run (no API key needed). LLM evaluation requires `ANTHROPIC_API_KEY` and runs on CI.

## API Key Management

- Registration generates `api_key` → auto-saved to `~/.starfleet/api_key` (chmod 600)
- `GameClient` loads key: env `STARFLEET_API_KEY` > file > empty string
- Multi-account: override with `STARFLEET_API_KEY` env var

## Game Tick Loop

The server runs an async `tick_loop` (in `src/starfleet/server/tick.py`) as a background task on startup. It executes every second and handles resource production, completing building upgrades, and completing ship builds. All DB operations share a single `asyncio.Lock` (`_db_lock` in `db.py`).

## Authentication

Players authenticate via `X-API-Key` header. Registration generates a random API key (`sk_...`), stores its SHA256 hash, and returns the plaintext key once. The `get_current_player` dependency validates the header against the `players` table.

## Important Code Conventions

- `line-length = 100` (Ruff)
- Docstyle: Google convention
- All endpoint handlers are `async` and wrap DB mutations in `async with _db_lock`
- Building and ship configs are plain dicts of Pydantic models in `models.py`
- `tick.py` functions are synchronous (take `sqlite3.Connection`) but called inside the async lock

## CI/CD Requirements (Future)

Before any PR merges, CI must pass:

1. `PYTHONPATH=src uv run pytest tests/ -v` (all tests)
2. `uv run ruff check src/ tests/` (lint)
3. `uv run ruff format --check src/ tests/` (format)
4. `uv run mypy src/` (type check)
5. `PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py::TestDescriptionQuality -v` (harness static checks)
6. `PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py::TestToolSelection -v` (harness LLM evaluation — requires ANTHROPIC_API_KEY on CI)

## Reference Documents

- Design specs: `docs/superpowers/specs/`
- Implementation plans: `docs/superpowers/plans/`
- Harness dataset: `tests/harness/eval_dataset.jsonl`
- MCP spec: https://modelcontextprotocol.io/specification/2025-11-25/server/tools.md
