"""Shared test fixtures for the Viceroy test suite."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml

# Ensure scripts/ is importable
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def minimal_config() -> dict:
    """Load the minimal valid test configuration."""
    config_path = FIXTURES_DIR / "configs" / "minimal.yml"
    with open(config_path) as fh:
        return yaml.safe_load(fh)


@pytest.fixture
def full_config() -> dict:
    """Load the fully-specified test configuration."""
    config_path = FIXTURES_DIR / "configs" / "full.yml"
    with open(config_path) as fh:
        return yaml.safe_load(fh)


@pytest.fixture
def tmp_storage_root(tmp_path: Path) -> Path:
    """Provide a temporary directory for local storage tests."""
    root = tmp_path / "storage"
    root.mkdir()
    return root


@pytest.fixture
def mock_proxmox() -> MagicMock:
    """Provide a MagicMock of proxmoxer.ProxmoxAPI."""
    mock = MagicMock()
    mock.nodes.return_value = [
        {"node": "pve01", "status": "online"},
    ]
    mock.nodes.get.return_value = MagicMock()
    return mock
