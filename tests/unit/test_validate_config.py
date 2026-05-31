"""Unit tests for scripts/validate_config.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from validate_config import ConfigValidator

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
INVALID_DIR = FIXTURES_DIR / "configs" / "invalid"


def _load_fixture(name: str) -> dict:
    """Load a fixture config by filename."""
    path = FIXTURES_DIR / "configs" / name
    with open(path) as fh:
        return yaml.safe_load(fh)


def _load_invalid(name: str) -> dict:
    """Load an invalid fixture config by filename."""
    path = INVALID_DIR / name
    with open(path) as fh:
        return yaml.safe_load(fh)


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


class TestValidConfig:
    def test_valid_minimal_config_passes(self):
        config = _load_fixture("minimal.yml")
        validator = ConfigValidator(config, _make_versions())
        assert validator.validate() is True
        assert len(validator.errors) == 0

    def test_valid_full_config_passes(self):
        config = _load_fixture("full.yml")
        validator = ConfigValidator(config, _make_versions())
        assert validator.validate() is True
        assert len(validator.errors) == 0


class TestNetworkValidation:
    def test_overlapping_networks_raises_error(self):
        config = _load_invalid("overlapping-networks.yml")
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        overlap_errors = [
            e for e in validator.errors if "overlaps" in e.lower()
        ]
        assert len(overlap_errors) > 0

    def test_valid_non_overlapping_networks_passes(self):
        config = _load_fixture("minimal.yml")
        validator = ConfigValidator(config, _make_versions())
        validator._validate_networks()
        network_errors = [
            e for e in validator.errors if "network" in e.lower()
        ]
        assert len(network_errors) == 0


class TestModelValidation:
    def test_model_exceeding_vram_raises_error(self):
        config = _load_invalid("vram-exceeded.yml")
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        vram_errors = [e for e in validator.errors if "vram" in e.lower()]
        assert len(vram_errors) > 0

    def test_model_within_vram_passes(self):
        config = _load_fixture("minimal.yml")
        validator = ConfigValidator(config, _make_versions())
        validator._validate_models()
        vram_errors = [e for e in validator.errors if "vram" in e.lower()]
        assert len(vram_errors) == 0


class TestStorageValidation:
    def test_unknown_tier_in_defaults_raises_error(self):
        config = _load_invalid("unknown-tier.yml")
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        tier_errors = [
            e for e in validator.errors if "unknown pool" in e.lower()
        ]
        assert len(tier_errors) > 0


class TestGPUValidation:
    def test_missing_gpu_node_raises_error(self):
        config = _load_invalid("missing-gpu-node.yml")
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        gpu_errors = [e for e in validator.errors if "gpu" in e.lower()]
        assert len(gpu_errors) > 0


class TestServiceNameValidation:
    def test_duplicate_service_hostnames_raises_error(self):
        config = _load_fixture("minimal.yml")
        # Introduce a duplicate hostname
        config["services"]["duplicate_svc"] = {
            "ip": "10.0.1.20",
            "hostname": "ollama",  # Same as the existing ollama service
        }
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        dup_errors = [
            e for e in validator.errors if "duplicate" in e.lower()
        ]
        assert len(dup_errors) > 0


class TestInfrastructureProvider:
    def test_kubernetes_provider_raises_error(self):
        config = _load_fixture("minimal.yml")
        config["infrastructure"]["provider"] = "kubernetes"
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        k8s_errors = [
            e for e in validator.errors if "kubernetes" in e.lower()
        ]
        assert len(k8s_errors) > 0

    def test_unknown_provider_raises_error(self):
        config = _load_fixture("minimal.yml")
        config["infrastructure"]["provider"] = "nomad"
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        provider_errors = [
            e for e in validator.errors if "unknown provider" in e.lower()
        ]
        assert len(provider_errors) > 0


class TestSchemaValidation:
    def test_missing_viceroy_name_raises_error(self):
        config = _load_fixture("minimal.yml")
        config["viceroy"]["name"] = ""
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        name_errors = [
            e for e in validator.errors if "viceroy.name" in e
        ]
        assert len(name_errors) > 0

    def test_missing_required_top_level_key(self):
        config = _load_fixture("minimal.yml")
        del config["network"]
        validator = ConfigValidator(config, _make_versions())
        validator.validate()
        assert any("network" in e.lower() for e in validator.errors)
