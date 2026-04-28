"""FastAPI application entry point."""

import asyncio
import sqlite3

from fastapi import FastAPI

from starfleet.server.auth import RegisterRequest, register_player
from starfleet.server.base import router as base_router
from starfleet.server.db import create_tables, get_connection
from starfleet.server.tick import tick_loop

app = FastAPI(title="Starfleet Game Server", version="0.1.0")
app.include_router(base_router)

# Module-level db connection (will be overridden in tests)
_db_conn: sqlite3.Connection | None = None


def get_db() -> sqlite3.Connection:
    """Get the current database connection."""
    global _db_conn
    if _db_conn is None:
        _db_conn = get_connection()
        create_tables(_db_conn)
    return _db_conn


@app.on_event("startup")
async def startup() -> None:
    """Initialize database and start tick loop."""
    db = get_db()
    create_tables(db)
    asyncio.create_task(tick_loop())


@app.post("/api/v1/auth/register")
async def register(request: RegisterRequest) -> dict:
    """Register a new player."""
    result = await register_player(request.username, get_db())
    return result.model_dump()


@app.post("/api/v1/auth/login")
async def login(request: RegisterRequest) -> dict:
    """Login: for MVP, same as register (generates new API key)."""
    result = await register_player(request.username, get_db())
    return result.model_dump()
