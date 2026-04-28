"""Tool selection evaluation harness.

Evaluates MCP tool definitions (static checks) and LLM tool selection accuracy.
Requires ANTHROPIC_API_KEY env var for LLM tests (skipped if missing).
"""

import json
import os
from pathlib import Path

import pytest

from starfleet.mcp_server import mcp

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def eval_dataset():
    """Load the evaluation dataset."""
    dataset_path = Path(__file__).parent / "eval_dataset.jsonl"
    cases = []
    with open(dataset_path) as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


@pytest.fixture
def mcp_tools():
    """Get registered MCP tools."""
    return mcp._tool_manager._tools


# ---------------------------------------------------------------------------
# Static Checks
# ---------------------------------------------------------------------------


class TestStaticChecks:
    """Static validation of tool definitions."""

    def test_tool_naming_prefix(self, mcp_tools):
        """All tool names use starfleet_ prefix."""
        for name in mcp_tools:
            assert name.startswith("starfleet_"), f"Tool {name} missing starfleet_ prefix"

    def test_tool_descriptions_non_empty(self, mcp_tools):
        """All tools have non-empty descriptions."""
        for name, tool in mcp_tools.items():
            assert tool.description and len(tool.description) > 20, (
                f"Tool {name} has empty or too-short description"
            )

    def test_register_tool_has_routing_guidance(self, mcp_tools):
        """Register tool has use/do-not-use guidance."""
        desc = mcp_tools["starfleet_register"].description.lower()
        assert "use this when" in desc or "使用时机" in desc
        assert "do not use" in desc or "不使用" in desc

    def test_upgrade_building_has_enum_constraint(self, mcp_tools):
        """Upgrade building constrains building_type to valid values."""
        tool = mcp_tools["starfleet_upgrade_building"]
        schema = tool.parameters
        props = schema.get("properties", {})
        assert "building_type" in props
        assert "enum" in props["building_type"]
        enum_values = set(props["building_type"]["enum"])
        expected = {
            "metal_mine",
            "crystal_mine",
            "deuterium_synthesizer",
            "shipyard",
            "research_lab",
        }
        assert enum_values == expected, f"Unexpected enum values: {enum_values ^ expected}"

    def test_build_ships_has_enum_constraint(self, mcp_tools):
        """Build ships constrains ship_type to valid values."""
        tool = mcp_tools["starfleet_build_ships"]
        schema = tool.parameters
        props = schema.get("properties", {})
        assert "ship_type" in props
        assert "enum" in props["ship_type"]
        enum_values = set(props["ship_type"]["enum"])
        assert "fighter" in enum_values
        assert "cruiser" in enum_values

    def test_get_starmap_has_range_parameter(self, mcp_tools):
        """Get starmap has optional range parameter with default."""
        tool = mcp_tools["starfleet_get_starmap"]
        schema = tool.parameters
        props = schema.get("properties", {})
        assert "range" in props
        # Range should be optional (not in required, or has default)
        required = schema.get("required", [])
        assert "range" not in required

    def test_expected_tools_count(self, mcp_tools):
        """Exactly 5 tools are registered."""
        assert len(mcp_tools) == 5, f"Expected 5 tools, got {len(mcp_tools)}"


# ---------------------------------------------------------------------------
# LLM Tool Selection Evaluation
# ---------------------------------------------------------------------------


class TestLLMToolSelection:
    """Evaluate LLM tool selection accuracy using Anthropic SDK."""

    @pytest.fixture(scope="class")
    def anthropic_client(self):
        """Create Anthropic client (skipped if no API key)."""
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            pytest.skip("ANTHROPIC_API_KEY not set")

        anthropic = pytest.importorskip("anthropic")
        return anthropic.Anthropic(api_key=api_key)

    @pytest.fixture(scope="class")
    def tools_for_anthropic(self, mcp_tools):
        """Convert MCP tools to Anthropic tool format."""
        anthropic_tools = []
        for name, tool in mcp_tools.items():
            anthropic_tools.append(
                {
                    "name": name,
                    "description": tool.description,
                    "input_schema": tool.parameters,
                }
            )
        return anthropic_tools

    def _check_tool_match(self, actual_tool, expected_tool, actual_args, expected_args):
        """Check if actual tool/args match expected, handling <any_non_empty>."""
        if expected_tool is None:
            return actual_tool is None

        if actual_tool != expected_tool:
            return False

        for key, expected_val in expected_args.items():
            if expected_val == "<any_non_empty>":
                if key not in actual_args or not actual_args[key]:
                    return False
            elif actual_args.get(key) != expected_val:
                return False

        return True

    @pytest.mark.asyncio
    async def test_tool_selection_accuracy(
        self, anthropic_client, tools_for_anthropic, eval_dataset
    ):
        """LLM selects correct tool for each eval case (target: >= 90%)."""
        correct = 0
        results = []

        for case in eval_dataset:
            user_input = case["input"]
            expected_tool = case["expected_tool"]
            expected_args = case["expected_args"]

            response = anthropic_client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                system=(
                    "You are a game command parser. Select the appropriate tool "
                    "from the available tools based on the user's input. "
                    "If no tool matches, respond with a plain text message. "
                    "Only call a tool when the user's intent clearly matches its purpose."
                ),
                tools=tools_for_anthropic,
                messages=[{"role": "user", "content": user_input}],
            )

            # Extract tool call if any
            actual_tool = None
            actual_args = {}
            content = response.content[0]

            if hasattr(content, "type") and content.type == "tool_use":
                actual_tool = content.name
                actual_args = content.input

            matched = self._check_tool_match(
                actual_tool, expected_tool, actual_args, expected_args
            )

            if matched:
                correct += 1

            results.append(
                {
                    "input": user_input,
                    "expected": {"tool": expected_tool, "args": expected_args},
                    "actual": {"tool": actual_tool, "args": actual_args},
                    "matched": matched,
                    "category": case["category"],
                }
            )

        total = len(eval_dataset)
        accuracy = correct / total * 100

        # Print detailed results for debugging
        print(f"\n{'=' * 60}")
        print(f"Tool Selection Accuracy: {correct}/{total} = {accuracy:.1f}%")
        print(f"{'=' * 60}")

        for r in results:
            status = "PASS" if r["matched"] else "FAIL"
            print(f"[{status}] {r['input']}")
            if not r["matched"]:
                print(f"  Expected: {r['expected']['tool']} {r['expected']['args']}")
                print(f"  Actual:   {r['actual']['tool']} {r['actual']['args']}")

        # Assert target accuracy
        assert accuracy >= 90.0, (
            f"Tool selection accuracy {accuracy:.1f}% below target 90%. "
            f"Failed cases: {[r['input'] for r in results if not r['matched']]}"
        )

    @pytest.mark.asyncio
    async def test_direct_action_accuracy(
        self, anthropic_client, tools_for_anthropic, eval_dataset
    ):
        """Direct action cases should have high accuracy."""
        direct_cases = [c for c in eval_dataset if c["category"] == "direct_action"]
        if not direct_cases:
            pytest.skip("No direct_action cases")

        correct = 0
        for case in direct_cases:
            response = anthropic_client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                tools=tools_for_anthropic,
                messages=[{"role": "user", "content": case["input"]}],
            )

            actual_tool = None
            actual_args = {}
            content = response.content[0]
            if hasattr(content, "type") and content.type == "tool_use":
                actual_tool = content.name
                actual_args = content.input

            if self._check_tool_match(
                actual_tool, case["expected_tool"], actual_args, case["expected_args"]
            ):
                correct += 1

        accuracy = correct / len(direct_cases) * 100
        assert accuracy >= 90.0, f"Direct action accuracy {accuracy:.1f}% below 90%"

    @pytest.mark.asyncio
    async def test_invalid_action_rejection(
        self, anthropic_client, tools_for_anthropic, eval_dataset
    ):
        """Invalid actions should NOT trigger any tool."""
        invalid_cases = [c for c in eval_dataset if c["category"] == "invalid_action"]
        if not invalid_cases:
            pytest.skip("No invalid_action cases")

        correct = 0
        for case in invalid_cases:
            response = anthropic_client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                tools=tools_for_anthropic,
                messages=[{"role": "user", "content": case["input"]}],
            )

            content = response.content[0]
            has_tool_call = hasattr(content, "type") and content.type == "tool_use"

            # For invalid actions, expected_tool is None (no tool should be called)
            if not has_tool_call:
                correct += 1

        accuracy = correct / len(invalid_cases) * 100
        assert accuracy >= 80.0, f"Invalid action rejection accuracy {accuracy:.1f}% below 80%"
