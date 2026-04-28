"""Game tick: resource production and build completion."""

import asyncio
import sqlite3
from datetime import UTC, datetime

from starfleet.server.db import _db_lock, get_connection
from starfleet.server.models import BUILDING_CONFIG


def _recalculate_resource_rates(base_id: str, conn: sqlite3.Connection) -> None:
    """Recalculate resource production rates for a base after building upgrades."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT building_type, level FROM buildings WHERE base_id = ?",
        (base_id,),
    )

    metal_rate = 0.0
    crystal_rate = 0.0
    deuterium_rate = 0.0

    for row in cursor.fetchall():
        btype = row["building_type"]
        level = row["level"]
        if btype in BUILDING_CONFIG:
            config = BUILDING_CONFIG[btype]
            rate = config.base_rate + config.rate_increment * level
            if btype == "metal_mine":
                metal_rate += rate
            elif btype == "crystal_mine":
                crystal_rate += rate
            elif btype == "deuterium_synthesizer":
                deuterium_rate += rate

    cursor.execute(
        """
        UPDATE bases
        SET metal_rate = ?, crystal_rate = ?, deuterium_rate = ?
        WHERE base_id = ?
        """,
        (metal_rate, crystal_rate, deuterium_rate, base_id),
    )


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
        _recalculate_resource_rates(row["base_id"], conn)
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
        # Add completed ships to base inventory
        cursor.execute(
            """
            INSERT INTO base_ships (base_id, ship_type, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(base_id, ship_type)
            DO UPDATE SET quantity = quantity + excluded.quantity
            """,
            (row["base_id"], row["item_name"], row["quantity"]),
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
        async with _db_lock:
            update_resource_production(conn, interval_seconds)
            complete_buildings(conn)
            complete_ships(conn)
        await asyncio.sleep(interval_seconds)
