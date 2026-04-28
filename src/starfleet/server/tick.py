"""Game tick: resource production and build completion."""

import asyncio
import sqlite3
from datetime import UTC, datetime

from starfleet.server.db import get_connection


def update_resource_production(conn: sqlite3.Connection, delta_seconds: float) -> None:
    """Update resources for all bases based on production rates."""
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE bases
        SET metal = metal + (metal_rate / 3600.0 * ?),
            crystal = crystal + (crystal_rate / 3600.0 * ?),
            deuterium = deuterium + (deuterium_rate / 3600.0 * ?)
        """,
        (delta_seconds, delta_seconds, delta_seconds),
    )
    conn.commit()


def complete_buildings(conn: sqlite3.Connection) -> list[dict]:
    """Complete buildings whose upgrade time has passed."""
    now = datetime.now(UTC).isoformat()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT building_id, base_id, building_type, level
        FROM buildings
        WHERE upgrade_end_time IS NOT NULL AND upgrade_end_time <= ?
        """,
        (now,),
    )
    completed = []
    for row in cursor.fetchall():
        cursor.execute(
            """
            UPDATE buildings
            SET level = level + 1, upgrade_end_time = NULL
            WHERE building_id = ?
            """,
            (row["building_id"],),
        )
        completed.append(
            {
                "base_id": row["base_id"],
                "building_type": row["building_type"],
                "new_level": row["level"] + 1,
            }
        )
    conn.commit()
    return completed


def complete_ships(conn: sqlite3.Connection) -> list[dict]:
    """Complete ship builds whose time has passed."""
    now = datetime.now(UTC).isoformat()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT queue_id, base_id, item_name, quantity
        FROM build_queue
        WHERE completed = FALSE AND end_time <= ?
        """,
        (now,),
    )
    completed = []
    for row in cursor.fetchall():
        cursor.execute(
            "UPDATE build_queue SET completed = TRUE WHERE queue_id = ?",
            (row["queue_id"],),
        )
        completed.append(
            {
                "base_id": row["base_id"],
                "ship_type": row["item_name"],
                "quantity": row["quantity"],
            }
        )
    conn.commit()
    return completed


async def tick_loop(interval_seconds: float = 1.0) -> None:
    """Run the game tick loop indefinitely."""
    conn = get_connection()
    while True:
        update_resource_production(conn, interval_seconds)
        complete_buildings(conn)
        complete_ships(conn)
        await asyncio.sleep(interval_seconds)
