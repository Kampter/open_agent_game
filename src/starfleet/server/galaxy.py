"""Galaxy generation and starmap operations."""

import sqlite3
import uuid
from random import choice, randint, uniform

from fastapi import APIRouter, Depends

from starfleet.server.auth import Player, get_current_player
from starfleet.server.db import _db_lock

router = APIRouter(prefix="/api/v1/galaxy")


def get_db() -> sqlite3.Connection:
    """Get database connection."""
    from starfleet.server.main import get_db as main_get_db

    return main_get_db()


SYSTEM_NAMES = [
    "Alpha Centauri",
    "Betelgeuse",
    "Vega",
    "Sirius",
    "Rigel",
    "Antares",
    "Arcturus",
    "Altair",
    "Deneb",
    "Spica",
    "Pollux",
    "Castor",
    "Regulus",
    "Procyon",
    "Achernar",
]


def generate_galaxy(conn: sqlite3.Connection, radius: int = 50) -> None:
    """Generate galaxy systems within a cube of given radius."""
    cursor = conn.cursor()
    names_used = set()

    for x in range(-radius, radius + 1, 5):
        for y in range(-radius, radius + 1, 5):
            for z in range(-radius, radius + 1, 5):
                # Skip origin (player starts here)
                if x == 0 and y == 0 and z == 0:
                    continue

                # 30% chance a system exists at each grid point
                if uniform(0, 1) > 0.3:
                    continue

                name = choice(SYSTEM_NAMES)
                counter = 1
                while name in names_used:
                    name = f"{choice(SYSTEM_NAMES)}-{counter}"
                    counter += 1
                names_used.add(name)

                system_id = f"sys_{uuid.uuid4().hex[:12]}"
                cursor.execute(
                    """
                    INSERT INTO galaxy
                    (system_id, pos_x, pos_y, pos_z, name,
                     resource_metal, resource_crystal, resource_deuterium)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        system_id,
                        x + randint(-2, 2),
                        y + randint(-2, 2),
                        z + randint(-2, 2),
                        name,
                        randint(1000, 10000),
                        randint(500, 5000),
                        randint(200, 2000),
                    ),
                )
    conn.commit()


@router.get("/scan")
async def scan_galaxy(
    range: int = 10,
    player: Player = Depends(get_current_player),  # noqa: B008
    conn: sqlite3.Connection = Depends(get_db),  # noqa: B008
) -> dict:
    """Scan nearby galaxy systems."""
    async with _db_lock:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT pos_x, pos_y, pos_z FROM bases WHERE player_id = ?",
            (player.player_id,),
        )
        base = cursor.fetchone()
        if not base:
            return {"systems": []}

        bx, by, bz = base["pos_x"], base["pos_y"], base["pos_z"]

        cursor.execute(
            """
            SELECT pos_x, pos_y, pos_z, name, owner_id,
                   resource_metal, resource_crystal, resource_deuterium
            FROM galaxy
            WHERE ABS(pos_x - ?) <= ? AND ABS(pos_y - ?) <= ? AND ABS(pos_z - ?) <= ?
            ORDER BY (
                (pos_x - ?) * (pos_x - ?)
                + (pos_y - ?) * (pos_y - ?)
                + (pos_z - ?) * (pos_z - ?)
            )
            LIMIT 50
            """,
            (bx, range, by, range, bz, range, bx, bx, by, by, bz, bz),
        )

        systems = []
        for row in cursor.fetchall():
            systems.append(
                {
                    "position": [row["pos_x"], row["pos_y"], row["pos_z"]],
                    "name": row["name"],
                    "owner": row["owner_id"] or None,
                    "resources": {
                        "metal": row["resource_metal"],
                        "crystal": row["resource_crystal"],
                        "deuterium": row["resource_deuterium"],
                    },
                }
            )

    return {"systems": systems}
