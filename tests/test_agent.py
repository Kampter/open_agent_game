"""Tests for the AI agent."""

import pytest

from starfleet.agent.agent import StarfleetAgent
from starfleet.agent.tools import TOOLS


def test_tools_list_is_not_empty() -> None:
    """TOOLS list contains at least one tool definition."""
    assert len(TOOLS) > 0


def test_tools_have_required_fields() -> None:
    """Each tool has name, description, and parameters inside function."""
    for tool in TOOLS:
        assert "type" in tool
        assert "function" in tool
        func = tool["function"]
        assert "name" in func
        assert "description" in func
        assert "parameters" in func


def test_agent_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """StarfleetAgent requires OPENAI_API_KEY env var."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        StarfleetAgent()


def test_agent_initializes_with_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """StarfleetAgent initializes when OPENAI_API_KEY is set."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    agent = StarfleetAgent()
    assert agent.model == "gpt-4o-mini"
