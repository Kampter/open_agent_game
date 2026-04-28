"""Verify project scaffold is in place."""

from pathlib import Path


def test_directory_structure_exists():
    """All required directories exist."""
    root = Path(__file__).parent.parent
    assert (root / "src" / "starfleet" / "server").exists()
    assert (root / "src" / "starfleet" / "agent").exists()
    assert (root / "src" / "starfleet" / "client").exists()
    assert (root / "tests").exists()


def test_pyproject_toml_exists():
    """pyproject.toml exists with correct project name."""
    root = Path(__file__).parent.parent
    pyproject = root / "pyproject.toml"
    assert pyproject.exists()
    content = pyproject.read_text()
    assert 'name = "starfleet"' in content
