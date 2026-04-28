"""Pydantic models and game configuration."""

from pydantic import BaseModel, Field


class Resources(BaseModel):
    """Resource amounts."""

    metal: float = 0.0
    crystal: float = 0.0
    deuterium: float = 0.0


class BuildingConfigModel(BaseModel):
    """Configuration for a building type."""

    name: str
    base_cost: Resources
    cost_multiplier: float
    base_rate: float = 0.0
    rate_increment: float = 0.0
    build_time_seconds: int


class ShipConfigModel(BaseModel):
    """Configuration for a ship type."""

    name: str
    cost: Resources
    build_time_seconds: int
    attack: int
    defense: int
    shield: int = 0
    hull: int = 100
    speed: int = 10000
    cargo: int = 50


BUILDING_CONFIG: dict[str, BuildingConfigModel] = {
    "metal_mine": BuildingConfigModel(
        name="Metal Mine",
        base_cost=Resources(metal=60, crystal=15),
        cost_multiplier=1.5,
        base_rate=30.0,
        rate_increment=15.0,
        build_time_seconds=120,
    ),
    "crystal_mine": BuildingConfigModel(
        name="Crystal Mine",
        base_cost=Resources(metal=48, crystal=24),
        cost_multiplier=1.6,
        base_rate=20.0,
        rate_increment=10.0,
        build_time_seconds=180,
    ),
    "deuterium_synthesizer": BuildingConfigModel(
        name="Deuterium Synthesizer",
        base_cost=Resources(metal=225, crystal=75),
        cost_multiplier=1.5,
        base_rate=10.0,
        rate_increment=5.0,
        build_time_seconds=300,
    ),
    "shipyard": BuildingConfigModel(
        name="Shipyard",
        base_cost=Resources(metal=400, crystal=200),
        cost_multiplier=2.0,
        build_time_seconds=600,
    ),
    "research_lab": BuildingConfigModel(
        name="Research Lab",
        base_cost=Resources(metal=200, crystal=400),
        cost_multiplier=2.0,
        build_time_seconds=900,
    ),
}

SHIP_CONFIG: dict[str, ShipConfigModel] = {
    "fighter": ShipConfigModel(
        name="Fighter",
        cost=Resources(metal=3000, crystal=1000),
        build_time_seconds=300,
        attack=50,
        defense=10,
        shield=25,
        hull=100,
        speed=12500,
        cargo=50,
    ),
    "cruiser": ShipConfigModel(
        name="Cruiser",
        cost=Resources(metal=20000, crystal=7000, deuterium=2000),
        build_time_seconds=1200,
        attack=400,
        defense=100,
        shield=200,
        hull=800,
        speed=15000,
        cargo=800,
    ),
}


# Export aliases for tests
BuildingConfig = BuildingConfigModel
ShipConfig = ShipConfigModel
