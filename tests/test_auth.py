"""Tests for authentication system."""

import pytest
from asgiref.testing import ApplicationCommunicator
from httpx import AsyncClient, ASGITransport

from starfleet.server.db import create_tables, get_connection
from starfleet.server.main import app


@pytest.fixture
async def test_client() -> AsyncClient:
    """Create an async test client with a fresh database."""
    from starfleet.server import main
    main._db_conn = get_connection(":memory:")
    create_tables(main._db_conn)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.asyncio
async def test_register_creates_player(test_client: AsyncClient) -> None:
    """POST /api/v1/auth/register creates a new player with API key."""
    response = await test_client.post("/api/v1/auth/register", json={"username": "testuser"})
    assert response.status_code == 200
    data = response.json()
    assert "player_id" in data
    assert "api_key" in data
    assert data["api_key"].startswith("sk_")


@pytest.mark.asyncio
async def test_login_returns_api_key(test_client: AsyncClient) -> None:
    """POST /api/v1/auth/login returns an API key."""
    response = await test_client.post("/api/v1/auth/login", json={"username": "loginuser"})
    assert response.status_code == 200
    data = response.json()
    assert data["api_key"].startswith("sk_")


@pytest.mark.asyncio
async def test_duplicate_username_returns_400(test_client: AsyncClient) -> None:
    """Registering duplicate username returns 400."""
    await test_client.post("/api/v1/auth/register", json={"username": "dupuser"})
    response = await test_client.post("/api/v1/auth/register", json={"username": "dupuser"})
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]
