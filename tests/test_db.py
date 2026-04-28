"""Tests for database layer."""

import sqlite3
from pathlib import Path

import pytest


@pytest.fixture
def test_db_path(tmp_path: Path) -> Path:
    """Return a temporary database file path."""
    return tmp_path / "test.db"


def test_database_can_be_created(test_db_path: Path) -> None:
    """A SQLite database file can be created and connected."""
    conn = sqlite3.connect(str(test_db_path))
    cursor = conn.cursor()
    cursor.execute("SELECT 1")
    result = cursor.fetchone()
    conn.close()
    assert result == (1,)
    assert test_db_path.exists()


from starfleet.server.db import create_tables, get_connection


def test_create_tables_makes_all_tables(test_db_path: Path) -> None:
    """create_tables creates all required tables."""
    conn = get_connection(str(test_db_path))
    create_tables(conn)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = {row[0] for row in cursor.fetchall()}
    conn.close()
    assert "players" in tables
    assert "bases" in tables
    assert "buildings" in tables
    assert "build_queue" in tables
    assert "fleets" in tables
    assert "fleet_ships" in tables
    assert "galaxy" in tables
    assert "audit_logs" in tables


from starfleet.server.models import (
    BUILDING_CONFIG,
    SHIP_CONFIG,
    BuildingConfig,
    ShipConfig,
)


def test_building_config_has_metal_mine() -> None:
    """BUILDING_CONFIG contains metal_mine with required fields."""
    config = BUILDING_CONFIG["metal_mine"]
    assert config.name == "Metal Mine"
    assert config.base_cost.metal > 0
    assert config.cost_multiplier > 1.0
    assert config.base_rate > 0


def test_ship_config_has_fighter() -> None:
    """SHIP_CONFIG contains fighter with required fields."""
    config = SHIP_CONFIG["fighter"]
    assert config.name == "Fighter"
    assert config.cost.metal > 0
    assert config.build_time_seconds > 0
    assert config.attack > 0
