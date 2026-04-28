"""Authentication: registration, login, API Key validation."""

import secrets
import sqlite3
import uuid

from fastapi import Header, HTTPException
from pydantic import BaseModel


class RegisterRequest(BaseModel):
    """Request body for player registration."""

    username: str


class AuthResponse(BaseModel):
    """Response with player ID and API key."""

    player_id: str
    api_key: str
    message: str = "Save this API key! It will not be shown again."


class Player(BaseModel):
    """Player model."""

    player_id: str
    username: str


def hash_api_key(api_key: str) -> str:
    """Simple hash for API key storage (MVP: plaintext prefix + hash)."""
    import hashlib

    return hashlib.sha256(api_key.encode()).hexdigest()


def generate_api_key() -> str:
    """Generate a random API key."""
    return f"sk_{secrets.token_urlsafe(32)}"


async def register_player(username: str, conn: sqlite3.Connection) -> AuthResponse:
    """Register a new player."""
    cursor = conn.cursor()
    cursor.execute("SELECT player_id FROM players WHERE username = ?", (username,))
    if cursor.fetchone():
        raise HTTPException(status_code=400, detail="Username already exists")

    player_id = f"player_{uuid.uuid4().hex[:12]}"
    api_key = generate_api_key()
    api_key_hash = hash_api_key(api_key)

    cursor.execute(
        "INSERT INTO players (player_id, username, api_key_hash) VALUES (?, ?, ?)",
        (player_id, username, api_key_hash),
    )
    conn.commit()

    # Import here to avoid circular import
    from starfleet.server.base import create_player_base

    create_player_base(player_id, conn)

    return AuthResponse(player_id=player_id, api_key=api_key)


async def get_player_by_api_key(api_key: str, conn: sqlite3.Connection) -> Player:
    """Validate API key and return player."""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key")

    api_key_hash = hash_api_key(api_key)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT player_id, username FROM players WHERE api_key_hash = ?",
        (api_key_hash,),
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid API key")

    return Player(player_id=row["player_id"], username=row["username"])


async def get_current_player(
    x_api_key: str = Header(..., alias="X-API-Key"),
) -> Player:
    """FastAPI dependency to validate API key from header."""
    from starfleet.server.db import _db_lock
    from starfleet.server.main import get_db as main_get_db

    conn = main_get_db()
    async with _db_lock:
        return await get_player_by_api_key(x_api_key, conn)
