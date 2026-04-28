"""SQLite database connection and schema."""

import asyncio
import sqlite3
from pathlib import Path

_db_lock = asyncio.Lock()


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Get a SQLite connection."""
    if db_path is None:
        db_path = str(Path.home() / ".starfleet" / "game.db")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(conn: sqlite3.Connection) -> None:
    """Create all game tables."""
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS players (
            player_id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            api_key_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS bases (
            base_id TEXT PRIMARY KEY,
            player_id TEXT NOT NULL REFERENCES players(player_id),
            name TEXT DEFAULT 'Main Base',
            pos_x INTEGER DEFAULT 0,
            pos_y INTEGER DEFAULT 0,
            pos_z INTEGER DEFAULT 0,
            metal REAL DEFAULT 500.0,
            crystal REAL DEFAULT 300.0,
            deuterium REAL DEFAULT 100.0,
            energy REAL DEFAULT 0.0,
            metal_rate REAL DEFAULT 30.0,
            crystal_rate REAL DEFAULT 20.0,
            deuterium_rate REAL DEFAULT 10.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS buildings (
            building_id TEXT PRIMARY KEY,
            base_id TEXT NOT NULL REFERENCES bases(base_id),
            building_type TEXT NOT NULL,
            level INTEGER DEFAULT 0,
            upgrade_end_time TIMESTAMP,
            UNIQUE(base_id, building_type)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS build_queue (
            queue_id TEXT PRIMARY KEY,
            base_id TEXT NOT NULL REFERENCES bases(base_id),
            item_type TEXT NOT NULL,
            item_name TEXT NOT NULL,
            target_level INTEGER,
            quantity INTEGER,
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP NOT NULL,
            completed BOOLEAN DEFAULT FALSE
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS fleets (
            fleet_id TEXT PRIMARY KEY,
            player_id TEXT NOT NULL REFERENCES players(player_id),
            base_id TEXT NOT NULL REFERENCES bases(base_id),
            name TEXT DEFAULT 'Fleet',
            status TEXT DEFAULT 'docked',
            mission TEXT,
            dest_x INTEGER,
            dest_y INTEGER,
            dest_z INTEGER,
            departure_time TIMESTAMP,
            arrival_time TIMESTAMP
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS fleet_ships (
            fleet_id TEXT NOT NULL REFERENCES fleets(fleet_id),
            ship_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            PRIMARY KEY(fleet_id, ship_type)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS galaxy (
            system_id TEXT PRIMARY KEY,
            pos_x INTEGER NOT NULL,
            pos_y INTEGER NOT NULL,
            pos_z INTEGER NOT NULL,
            name TEXT,
            owner_id TEXT REFERENCES players(player_id),
            resource_metal REAL DEFAULT 0,
            resource_crystal REAL DEFAULT 0,
            resource_deuterium REAL DEFAULT 0,
            UNIQUE(pos_x, pos_y, pos_z)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS base_ships (
            base_id TEXT NOT NULL REFERENCES bases(base_id),
            ship_type TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(base_id, ship_type)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            log_id TEXT PRIMARY KEY,
            player_id TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    conn.commit()
