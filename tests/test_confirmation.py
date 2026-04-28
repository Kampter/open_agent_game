"""Tests for Human-in-Loop confirmation."""

import pytest

from starfleet.agent.agent import CONFIRMATION_REQUIRED, requires_confirmation


def test_attack_requires_confirmation() -> None:
    """Attack actions require confirmation."""
    assert "attack" in CONFIRMATION_REQUIRED
    assert requires_confirmation("attack") is True


def test_building_upgrade_does_not_require_confirmation() -> None:
    """Building upgrade does not require confirmation by default."""
    assert requires_confirmation("upgrade_building") is False
