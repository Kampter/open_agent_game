"""Tool selection evaluation harness for Starfleet MCP.

Evaluates whether Claude correctly routes user inputs to the right MCP tools.
Inspired by Berkeley Function Calling Leaderboard (BFCL) methodology.

Usage:
    # Static checks (no API key needed)
    PYTHONPATH=src uv run pytest tests/harness/test_tool_selection.py::TestDescriptionQuality -v

    # LLM evaluation (requires ANTHROPIC_API_KEY)
    ANTHROPIC_API_KEY=sk-xxx PYTHONPATH=src uv run pytest \
        tests/harness/test_tool_selection.py::TestToolSelection -v
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest


def load_eval_dataset() -> list[dict[str, Any]]:
    """Load evaluation dataset from JSONL file."""
    dataset_path = Path(__file__).parent / "eval_dataset.jsonl"
    cases = []
    with open(dataset_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            cases.append(data)
    return cases


class TestDescriptionQuality:
    """Static checks on tool description quality."""

    def test_descriptions_have_usage_guidance(self):
        """Every tool description must have 'Use this when'."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tool_manager._tools.items():
            desc_lower = tool.description.lower()
            assert "use this when" in desc_lower, (
                f"Tool {name} missing 'Use this when' guidance"
            )

    def test_descriptions_have_negative_guidance(self):
        """Every tool description should have 'Do NOT use'."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tool_manager._tools.items():
            desc_lower = tool.description.lower()
            assert "do not use" in desc_lower, (
                f"Tool {name} missing 'Do NOT use' guidance"
            )

    def test_descriptions_have_error_guidance(self):
        """Every action tool should document failure modes."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tool_manager._tools.items():
            desc_lower = tool.description.lower()
            if name in ("starfleet_get_base_status", "starfleet_get_starmap"):
                continue
            assert "fail" in desc_lower or "error" in desc_lower, (
                f"Action tool {name} missing error/failure documentation"
            )

    def test_tool_names_follow_convention(self):
        """Tool names use starfleet_ prefix and valid characters."""
        from starfleet.mcp_server import mcp

        for name in mcp._tool_manager._tools:
            assert name.startswith("starfleet_"), f"Tool {name} missing starfleet_ prefix"
            assert len(name) <= 64, f"Tool {name} exceeds 64 chars"
            valid_chars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")
            assert all(c in valid_chars for c in name), f"Tool {name} has invalid chars"

    def test_enum_parameters_have_descriptions(self):
        """Enum parameters have helpful descriptions."""
        from starfleet.mcp_server import mcp

        for name, tool in mcp._tool_manager._tools.items():
            schema = tool.parameters
            props = schema.get("properties", {})
            for param_name, param in props.items():
                assert "description" in param, (
                    f"Tool {name} param {param_name} missing description"
                )
                if "enum" in param:
                    assert len(param["enum"]) > 0, (
                        f"Tool {name} param {param_name} has empty enum"
                    )


# Skip LLM evaluation if no API key
llm_skip = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="ANTHROPIC_API_KEY required for LLM evaluation",
)


@dataclass
class EvalCase:
    """Single evaluation case."""
    input: str
    expected_tool: str | None
    expected_args: dict[str, Any]
    category: str
    description: str


def match_args(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    """Check if actual args match expected (with wildcard support)."""
    for key, expected_val in expected.items():
        if key not in actual:
            return False
        actual_val = actual[key]
        if expected_val == "<any_non_empty>":
            if not actual_val:
                return False
        elif actual_val != expected_val:
            return False
    return True


def build_tool_schemas() -> list[dict[str, Any]]:
    """Build MCP tool schemas in Anthropic tool format."""
    return [
        {
            "name": "starfleet_register",
            "description": (
                "Register a new player and create a starting base. "
                "Use this when the player wants to start playing, create an account, "
                "or asks how to register. Do NOT use when the player already has an account."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "username": {
                        "type": "string",
                        "description": "Unique player name, 1-32 characters",
                    }
                },
                "required": ["username"],
            },
        },
        {
            "name": "starfleet_get_base_status",
            "description": (
                "Get the complete status of the player's base including resources, "
                "buildings, build queue, and fleet. Use this when the player asks about "
                "their base, resources, buildings, or fleet. Do NOT use when the player "
                "wants to perform an action."
            ),
            "input_schema": {
                "type": "object",
                "additionalProperties": False,
            },
        },
        {
            "name": "starfleet_upgrade_building",
            "description": (
                "Upgrade a building to the next level. Use this when the player wants to "
                "improve resource production (metal mine, crystal mine, deuterium synthesizer), "
                "unlock ship types (shipyard), or enable research (research lab). "
                "Do NOT use for ships (ships cannot be upgraded)."
            ),
            "input_schema": {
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
                        "description": "Type of building to upgrade",
                    }
                },
                "required": ["building_type"],
            },
        },
        {
            "name": "starfleet_build_ships",
            "description": (
                "Build ships at the shipyard. Use this when the player wants to build "
                "fighters or cruisers. Do NOT use to upgrade the shipyard itself."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "ship_type": {
                        "type": "string",
                        "enum": ["fighter", "cruiser"],
                        "description": "Type of ship to build",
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
        {
            "name": "starfleet_get_starmap",
            "description": (
                "Scan nearby galaxy systems. Use this when the player wants to explore "
                "or see what's around them. Do NOT use when asking about their own base."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "range": {
                        "type": "integer",
                        "default": 10,
                        "description": "Scan radius in parsecs",
                    }
                },
            },
        },
    ]


@llm_skip
class TestToolSelection:
    """Evaluate LLM tool selection accuracy."""

    @pytest.mark.asyncio
    async def test_tool_selection_accuracy(self):
        """Run full evaluation and report results."""
        try:
            import anthropic
        except ImportError:
            pytest.skip("anthropic package not installed")

        client = anthropic.AsyncAnthropic()
        tools = build_tool_schemas()
        eval_cases_raw = load_eval_dataset()

        results = []
        for case_raw in eval_cases_raw:
            case = EvalCase(
                input=case_raw["input"],
                expected_tool=case_raw["expected_tool"],
                expected_args=case_raw["expected_args"],
                category=case_raw["category"],
                description=case_raw["description"],
            )

            response = await client.messages.create(
                model="claude-sonnet-4-6",
                messages=[{"role": "user", "content": case.input}],
                tools=tools,
                tool_choice="auto",
                max_tokens=1024,
            )

            # Extract tool calls
            tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
            actual_tool = tool_use_blocks[0].name if tool_use_blocks else None
            actual_args = tool_use_blocks[0].input if tool_use_blocks else {}

            # Score
            tool_match = actual_tool == case.expected_tool
            args_match = match_args(actual_args, case.expected_args)
            passed = tool_match and args_match

            results.append({
                "input": case.input,
                "expected_tool": case.expected_tool,
                "actual_tool": actual_tool,
                "passed": passed,
                "category": case.category,
                "description": case.description,
            })

        # Report
        self._print_report(results)

        # Assert overall pass rate
        passed_count = sum(1 for r in results if r["passed"])
        total = len(results)
        pass_rate = passed_count / total

        # Category breakdown
        categories = {}
        for r in results:
            cat = r["category"]
            if cat not in categories:
                categories[cat] = {"passed": 0, "total": 0}
            categories[cat]["total"] += 1
            if r["passed"]:
                categories[cat]["passed"] += 1

        print("\n" + "=" * 60)
        print("CATEGORY BREAKDOWN")
        print("=" * 60)
        for cat, stats in sorted(categories.items()):
            rate = stats["passed"] / stats["total"] * 100
            status = "PASS" if rate >= 90 else "FAIL"
            print(f"  {cat:20s}: {stats['passed']}/{stats['total']} ({rate:.0f}%) [{status}]")

        print(f"\nOverall: {passed_count}/{total} ({pass_rate * 100:.0f}%)")
        assert pass_rate >= 0.90, f"Pass rate {pass_rate * 100:.0f}% below 90% threshold"

    def _print_report(self, results: list[dict]) -> None:
        """Print detailed evaluation report."""
        print("\n" + "=" * 60)
        print("TOOL SELECTION EVALUATION REPORT")
        print("=" * 60)

        for r in results:
            status = "PASS" if r["passed"] else "FAIL"
            marker = "  " if r["passed"] else "!!"
            print(
                f"{marker} [{status}] {r['input'][:40]:40s} "
                f"expected={r['expected_tool'] or 'none':25s} "
                f"actual={r['actual_tool'] or 'none':25s}"
            )
            if not r["passed"]:
                print(f"      ({r['description']})")
