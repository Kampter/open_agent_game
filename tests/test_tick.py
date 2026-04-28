"""Tests for game tick (resource production, build completion)."""

import sqlite3
from datetime import UTC, datetime

import pytest

from starfleet.server.db import create_tables, get_connection
from starfleet.server.tick import (
    complete_buildings,
    complete_ships,
    update_resource_production,
)


@pytest.fixture
def test_db() -> sqlite3.Connection:
    """Fresh in-memory database with tables and test data."""
    conn = get_connection(":memory:")
    create_tables(conn)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO players (player_id, username, api_key_hash) VALUES (?, ?, ?)",
        ("p1", "test", "hash"),
    )
    cursor.execute(
        """
        INSERT INTO bases
        (base_id, player_id, metal, crystal, deuterium,
         metal_rate, crystal_rate, deuterium_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("b1", "p1", 100.0, 100.0, 100.0, 3600.0, 2400.0, 1200.0),
    )
    conn.commit()
    return conn


def test_update_resource_production_increases_resources(
    test_db: sqlite3.Connection,
) -> None:
    """update_resource_production increases resources based on rates."""
    update_resource_production(test_db, delta_seconds=1)
    cursor = test_db.cursor()
    cursor.execute("SELECT metal, crystal, deuterium FROM bases WHERE base_id = 'b1'")
    row = cursor.fetchone()
    # Rates are per hour, so 1 second should add rate/3600
    assert row["metal"] == 100.0 + 3600.0 / 3600.0  # +1.0
    assert row["crystal"] == 100.0 + 2400.0 / 3600.0  # +0.67


def test_complete_buildings_finishes_upgrades(
    test_db: sqlite3.Connection,
) -> None:
    """complete_buildings finishes upgrades past their end time."""
    cursor = test_db.cursor()
    cursor.execute(
        """
        INSERT INTO buildings
        (building_id, base_id, building_type, level, upgrade_end_time)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("bld1", "b1", "metal_mine", 1, datetime.now(UTC).isoformat()),
    )
    test_db.commit()

    completed = complete_buildings(test_db)
    assert len(completed) == 1
    assert completed[0]["building_type"] == "metal_mine"
    assert completed[0]["new_level"] == 2

    cursor.execute("SELECT level, upgrade_end_time FROM buildings WHERE building_id = 'bld1'")
    row = cursor.fetchone()
    assert row["level"] == 2
    assert row["upgrade_end_time"] is None


def test_complete_ships_finishes_builds(test_db: sqlite3.Connection) -> None:
    """complete_ships finishes ship builds past their end time."""
    cursor = test_db.cursor()
    cursor.execute(
        """
        INSERT INTO build_queue (queue_id, base_id, item_type, item_name, quantity, end_time)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("q1", "b1", "ship", "fighter", 5, datetime.now(UTC).isoformat()),
    )
    test_db.commit()

    completed = complete_ships(test_db)
    assert len(completed) == 1
    assert completed[0]["ship_type"] == "fighter"
    assert completed[0]["quantity"] == 5

    cursor.execute("SELECT completed FROM build_queue WHERE queue_id = 'q1'")
    row = cursor.fetchone()
    assert row["completed"]
