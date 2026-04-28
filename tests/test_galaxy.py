"""Tests for galaxy/starmap."""

import pytest
from httpx import AsyncClient, ASGITransport

from starfleet.server.db import create_tables, get_connection
from starfleet.server.main import app
from starfleet.server.galaxy import generate_galaxy


@pytest.fixture
async def test_client() -> AsyncClient:
    """Test client with fresh database."""
    from starfleet.server import main
    main._db_conn = get_connection(":memory:")
    create_tables(main._db_conn)
    generate_galaxy(main._db_conn, radius=5)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def registered_player(test_client: AsyncClient) -> dict:
    """Register a player."""
    response = await test_client.post("/api/v1/auth/register", json={"username": "galaxyuser"})
    assert response.status_code == 200
    return response.json()


@pytest.mark.asyncio
async def test_scan_returns_systems(
    test_client: AsyncClient, registered_player: dict
) -> None:
    """GET /api/v1/galaxy/scan returns nearby systems."""
    api_key = registered_player["api_key"]
    response = await test_client.get(
        "/api/v1/galaxy/scan?range=3",
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 200
    data = response.json()
    assert "systems" in data
    assert len(data["systems"]) > 0
