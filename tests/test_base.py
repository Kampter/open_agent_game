"""Tests for base operations."""

from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from starfleet.server.db import create_tables, get_connection
from starfleet.server.main import app


@pytest.fixture
async def test_client() -> AsyncClient:
    """Test client with fresh in-memory database."""
    from starfleet.server import main

    main._db_conn = get_connection(":memory:")
    create_tables(main._db_conn)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def registered_player(test_client: AsyncClient) -> dict:
    """Register a player and return player data with api_key."""
    response = await test_client.post("/api/v1/auth/register", json={"username": "baseuser"})
    assert response.status_code == 200
    return response.json()


@pytest.mark.asyncio
async def test_register_creates_base(test_client: AsyncClient, registered_player: dict) -> None:
    """Registration automatically creates a base for the player."""
    api_key = registered_player["api_key"]
    response = await test_client.get("/api/v1/base/status", headers={"X-API-Key": api_key})
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Main Base"
    assert "resources" in data
    assert data["resources"]["metal"] >= 0
    assert "fleet" in data


@pytest.mark.asyncio
async def test_upgrade_building_with_insufficient_resources(
    test_client: AsyncClient, registered_player: dict
) -> None:
    """Upgrading without enough resources returns 400."""
    api_key = registered_player["api_key"]
    response = await test_client.post(
        "/api/v1/base/building/upgrade",
        json={"building_type": "shipyard"},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "insufficient_resources"


@pytest.mark.asyncio
async def test_build_ships_with_insufficient_resources(
    test_client: AsyncClient, registered_player: dict
) -> None:
    """Building ships without enough resources returns 400."""
    api_key = registered_player["api_key"]
    response = await test_client.post(
        "/api/v1/base/ship/build",
        json={"ship_type": "fighter", "quantity": 100},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "insufficient_resources"


@pytest.mark.asyncio
async def test_build_ships_valid(test_client: AsyncClient, registered_player: dict) -> None:
    """Building 1 fighter with enough resources succeeds."""
    api_key = registered_player["api_key"]
    # Give player lots of resources for testing
    from starfleet.server.main import get_db

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE bases SET metal = 100000, crystal = 50000, deuterium = 20000 WHERE player_id = ?",
        (registered_player["player_id"],),
    )
    conn.commit()

    response = await test_client.post(
        "/api/v1/base/ship/build",
        json={"ship_type": "fighter", "quantity": 1},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "queued"
    assert data["ship_type"] == "fighter"
    assert data["quantity"] == 1


@pytest.mark.asyncio
async def test_build_ships_has_future_completion_time(
    test_client: AsyncClient, registered_player: dict
) -> None:
    """Building ships returns a future completion time, not instant."""
    api_key = registered_player["api_key"]
    from starfleet.server.main import get_db

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE bases SET metal = 100000, crystal = 50000, deuterium = 20000 WHERE player_id = ?",
        (registered_player["player_id"],),
    )
    conn.commit()

    response = await test_client.post(
        "/api/v1/base/ship/build",
        json={"ship_type": "fighter", "quantity": 2},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 200
    data = response.json()
    assert "completes_at" in data
    completes_at = datetime.fromisoformat(data["completes_at"])
    assert completes_at > datetime.now(UTC)


@pytest.mark.asyncio
async def test_upgrade_building_has_future_completion_time(
    test_client: AsyncClient, registered_player: dict
) -> None:
    """Upgrading a building returns a future completion time, not instant."""
    api_key = registered_player["api_key"]
    # Give enough resources for metal_mine upgrade (level 1 cost: 90 metal, 22.5 crystal)
    from starfleet.server.main import get_db

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE bases SET metal = 100000, crystal = 50000 WHERE player_id = ?",
        (registered_player["player_id"],),
    )
    conn.commit()

    response = await test_client.post(
        "/api/v1/base/building/upgrade",
        json={"building_type": "metal_mine"},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 200
    data = response.json()
    assert "completes_at" in data
    completes_at = datetime.fromisoformat(data["completes_at"])
    assert completes_at > datetime.now(UTC)


@pytest.mark.asyncio
async def test_invalid_building_type_returns_400(
    test_client: AsyncClient, registered_player: dict
) -> None:
    """Upgrading an invalid building type returns 400."""
    api_key = registered_player["api_key"]
    response = await test_client.post(
        "/api/v1/base/building/upgrade",
        json={"building_type": "death_star"},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 400
    assert "Invalid building type" in response.json()["detail"]
