"""Base operations: status, building upgrades, ship construction."""

import sqlite3
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from starfleet.server.auth import Player, get_current_player
from starfleet.server.db import _db_lock
from starfleet.server.models import BUILDING_CONFIG, SHIP_CONFIG

router = APIRouter(prefix="/api/v1/base")


def get_db() -> sqlite3.Connection:
    """Get database connection."""
    from starfleet.server.main import get_db as main_get_db

    return main_get_db()


def create_player_base(player_id: str, conn: sqlite3.Connection) -> None:
    """Create a base with default buildings for a new player."""
    base_id = f"base_{uuid.uuid4().hex[:12]}"
    cursor = conn.cursor()

    # Create base
    cursor.execute(
        """
        INSERT INTO bases (base_id, player_id, name, metal, crystal, deuterium)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (base_id, player_id, "Main Base", 500.0, 300.0, 100.0),
    )

    # Create default buildings at level 0
    default_buildings = [
        (f"bld_{uuid.uuid4().hex[:12]}", base_id, "metal_mine", 0),
        (f"bld_{uuid.uuid4().hex[:12]}", base_id, "crystal_mine", 0),
        (f"bld_{uuid.uuid4().hex[:12]}", base_id, "deuterium_synthesizer", 0),
        (f"bld_{uuid.uuid4().hex[:12]}", base_id, "shipyard", 0),
    ]
    cursor.executemany(
        "INSERT INTO buildings (building_id, base_id, building_type, level) VALUES (?, ?, ?, ?)",
        default_buildings,
    )

    conn.commit()


def get_player_base(player_id: str, conn: sqlite3.Connection) -> dict:
    """Get the player's base with buildings and resources."""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bases WHERE player_id = ?", (player_id,))
    base_row = cursor.fetchone()
    if not base_row:
        raise HTTPException(status_code=404, detail="Base not found")

    cursor.execute(
        "SELECT building_type, level, upgrade_end_time FROM buildings WHERE base_id = ?",
        (base_row["base_id"],),
    )
    buildings = {
        row["building_type"]: {
            "level": row["level"],
            "upgrading": row["upgrade_end_time"] is not None,
            "completes_at": row["upgrade_end_time"],
        }
        for row in cursor.fetchall()
    }

    cursor.execute(
        """
        SELECT item_name, quantity, end_time
        FROM build_queue
        WHERE base_id = ? AND completed = FALSE
        """,
        (base_row["base_id"],),
    )
    queue = [
        {"item": row["item_name"], "quantity": row["quantity"], "completes_at": row["end_time"]}
        for row in cursor.fetchall()
    ]

    cursor.execute(
        "SELECT ship_type, quantity FROM base_ships WHERE base_id = ?",
        (base_row["base_id"],),
    )
    fleet = {row["ship_type"]: row["quantity"] for row in cursor.fetchall()}

    return {
        "base_id": base_row["base_id"],
        "name": base_row["name"],
        "position": [base_row["pos_x"], base_row["pos_y"], base_row["pos_z"]],
        "resources": {
            "metal": round(base_row["metal"], 1),
            "crystal": round(base_row["crystal"], 1),
            "deuterium": round(base_row["deuterium"], 1),
        },
        "resource_rates": {
            "metal": round(base_row["metal_rate"], 1),
            "crystal": round(base_row["crystal_rate"], 1),
            "deuterium": round(base_row["deuterium_rate"], 1),
        },
        "buildings": buildings,
        "build_queue": queue,
        "fleet": fleet,
    }


@router.get("/status")
async def base_status(
    player: Player = Depends(get_current_player),  # noqa: B008
    conn: sqlite3.Connection = Depends(get_db),  # noqa: B008
) -> dict:
    """Get current base status."""
    async with _db_lock:
        return get_player_base(player.player_id, conn)


class UpgradeRequest(BaseModel):
    """Request to upgrade a building."""

    building_type: str


@router.post("/building/upgrade")
async def upgrade_building(
    request: UpgradeRequest,
    player: Player = Depends(get_current_player),  # noqa: B008
    conn: sqlite3.Connection = Depends(get_db),  # noqa: B008
) -> dict:
    """Upgrade a building to the next level."""
    if request.building_type not in BUILDING_CONFIG:
        raise HTTPException(status_code=400, detail="Invalid building type")

    async with _db_lock:
        cursor = conn.cursor()

        # Get base
        cursor.execute("SELECT base_id FROM bases WHERE player_id = ?", (player.player_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Base not found")
        base_id = row["base_id"]

        # Get current building level
        cursor.execute(
            "SELECT level FROM buildings WHERE base_id = ? AND building_type = ?",
            (base_id, request.building_type),
        )
        building_row = cursor.fetchone()
        if not building_row:
            raise HTTPException(status_code=400, detail="Invalid building type")

        current_level = building_row["level"]
        target_level = current_level + 1

        # Check if already upgrading
        cursor.execute(
            """
            SELECT 1 FROM buildings
            WHERE base_id = ? AND building_type = ? AND upgrade_end_time IS NOT NULL
            """,
            (base_id, request.building_type),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Building already upgrading")

        # Calculate cost
        config = BUILDING_CONFIG[request.building_type]
        multiplier = config.cost_multiplier**target_level
        cost_metal = config.base_cost.metal * multiplier
        cost_crystal = config.base_cost.crystal * multiplier

        # Check resources
        cursor.execute("SELECT metal, crystal FROM bases WHERE base_id = ?", (base_id,))
        base_res = cursor.fetchone()
        if base_res["metal"] < cost_metal or base_res["crystal"] < cost_crystal:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "insufficient_resources",
                    "needed": {"metal": round(cost_metal, 1), "crystal": round(cost_crystal, 1)},
                    "have": {
                        "metal": round(base_res["metal"], 1),
                        "crystal": round(base_res["crystal"], 1),
                    },
                },
            )

        # Deduct resources
        cursor.execute(
            "UPDATE bases SET metal = metal - ?, crystal = crystal - ? WHERE base_id = ?",
            (cost_metal, cost_crystal, base_id),
        )

        # Set upgrade timer using configured build time
        end_time = (datetime.now(UTC) + timedelta(seconds=config.build_time_seconds)).isoformat()
        cursor.execute(
            "UPDATE buildings SET upgrade_end_time = ? WHERE base_id = ? AND building_type = ?",
            (end_time, base_id, request.building_type),
        )

        conn.commit()

    return {
        "status": "queued",
        "building_type": request.building_type,
        "from_level": current_level,
        "to_level": target_level,
        "cost": {"metal": round(cost_metal, 1), "crystal": round(cost_crystal, 1)},
        "completes_at": end_time,
    }


class BuildShipRequest(BaseModel):
    """Request to build ships."""

    ship_type: str
    quantity: int


@router.post("/ship/build")
async def build_ships(
    request: BuildShipRequest,
    player: Player = Depends(get_current_player),  # noqa: B008
    conn: sqlite3.Connection = Depends(get_db),  # noqa: B008
) -> dict:
    """Build ships at the shipyard."""
    if request.quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1")

    if request.ship_type not in SHIP_CONFIG:
        raise HTTPException(status_code=400, detail="Invalid ship type")

    async with _db_lock:
        cursor = conn.cursor()
        cursor.execute("SELECT base_id FROM bases WHERE player_id = ?", (player.player_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Base not found")
        base_id = row["base_id"]

        config = SHIP_CONFIG[request.ship_type]
        total_cost_metal = config.cost.metal * request.quantity
        total_cost_crystal = config.cost.crystal * request.quantity
        total_cost_deuterium = (config.cost.deuterium or 0) * request.quantity

        cursor.execute("SELECT metal, crystal, deuterium FROM bases WHERE base_id = ?", (base_id,))
        base_res = cursor.fetchone()
        if (
            base_res["metal"] < total_cost_metal
            or base_res["crystal"] < total_cost_crystal
            or base_res["deuterium"] < total_cost_deuterium
        ):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "insufficient_resources",
                    "needed": {
                        "metal": total_cost_metal,
                        "crystal": total_cost_crystal,
                        "deuterium": total_cost_deuterium,
                    },
                },
            )

        cursor.execute(
            """
            UPDATE bases
            SET metal = metal - ?, crystal = crystal - ?, deuterium = deuterium - ?
            WHERE base_id = ?
            """,
            (total_cost_metal, total_cost_crystal, total_cost_deuterium, base_id),
        )

        queue_id = f"q_{uuid.uuid4().hex[:12]}"
        build_time = config.build_time_seconds * request.quantity
        end_time = (datetime.now(UTC) + timedelta(seconds=build_time)).isoformat()
        cursor.execute(
            """
            INSERT INTO build_queue (queue_id, base_id, item_type, item_name, quantity, end_time)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (queue_id, base_id, "ship", request.ship_type, request.quantity, end_time),
        )

        conn.commit()

    return {
        "status": "queued",
        "ship_type": request.ship_type,
        "quantity": request.quantity,
        "cost": {
            "metal": total_cost_metal,
            "crystal": total_cost_crystal,
            "deuterium": total_cost_deuterium,
        },
        "completes_at": end_time,
    }
