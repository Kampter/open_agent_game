"""Tool definitions for the OpenAI function-calling agent."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_base_status",
            "description": "Get the current status of the player's base "
            "including resources, buildings, and build queue",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "upgrade_building",
            "description": "Upgrade a building to the next level. Costs resources and takes time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "building_type": {
                        "type": "string",
                        "enum": [
                            "metal_mine",
                            "crystal_mine",
                            "deuterium_synthesizer",
                            "shipyard",
                            "research_lab",
                        ],
                        "description": "The type of building to upgrade",
                    }
                },
                "required": ["building_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "build_ships",
            "description": "Build ships at the shipyard. Costs resources and takes time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ship_type": {
                        "type": "string",
                        "enum": ["fighter", "cruiser"],
                        "description": "The type of ship to build",
                    },
                    "quantity": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "Number of ships to build",
                    },
                },
                "required": ["ship_type", "quantity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_starmap",
            "description": "Get a text representation of nearby galaxy systems",
            "parameters": {
                "type": "object",
                "properties": {
                    "range": {
                        "type": "integer",
                        "default": 10,
                        "description": "Scan range in parsecs",
                    }
                },
            },
        },
    },
]
