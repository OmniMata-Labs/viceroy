"""Integration tests for the config validation pipeline."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from config_loader import load_raw
from validate_config import ConfigValidator

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _make_versions() -> dict:
    """Return a minimal versions dict for validation."""
    return {
        "proxmox": {"minimum_version": "8.1"},
        "os": {"ubuntu_lts": "24.04"},
        "terraform": {"version": "1.10.3"},
        "packer": {"version": "1.11.0"},
        "ansible": {"version": "10.3.0"},
        "images": {},
        "native": {"ollama": "0.3.12"},
        "python": {},
    }


class TestConfigPipeline:
    def test_validate_minimal_config(self):
        """Load minimal.yml through the full pipeline and validate."""
        config_path = FIXTURES_DIR / "configs" / "minimal.yml"
        config = load_raw(config_path)

        validator = ConfigValidator(config, _make_versions())
        valid = validator.validate()

        assert valid is True, f"Errors: {validator.errors}"
        assert len(validator.errors) == 0

    def test_validate_full_config(self):
        """Load full.yml through the full pipeline and validate."""
        config_path = FIXTURES_DIR / "configs" / "full.yml"
        config = load_raw(config_path)

        validator = ConfigValidator(config, _make_versions())
        valid = validator.validate()

        assert valid is True, f"Errors: {validator.errors}"
        assert len(validator.errors) == 0

    def test_invalid_configs_fail_validation(self):
        """All invalid fixture configs should fail validation."""
        invalid_dir = FIXTURES_DIR / "configs" / "invalid"
        versions = _make_versions()

        for config_file in sorted(invalid_dir.glob("*.yml")):
            config = load_raw(config_file)
            validator = ConfigValidator(config, versions)
            valid = validator.validate()

            assert not valid, (
                f"{config_file.name} should have failed validation "
                f"but passed with 0 errors"
            )
