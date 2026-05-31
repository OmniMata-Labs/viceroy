#!/usr/bin/env python3
"""Viceroy configuration validator.

Validates config.yml against structural and semantic rules. Catches
errors that would cause failures during deployment.

Exit codes:
    0 — Validation passed.
    1 — Validation errors found.
    2 — File not found or parse error.

Usage::

    python3 validate_config.py --config config.yml
"""

from __future__ import annotations

import ipaddress
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import yaml

from config_loader import load_raw

logger = logging.getLogger(__name__)


class ConfigValidator:
    """Validates a Viceroy configuration dictionary."""

    def __init__(self, config: dict[str, Any], versions: dict[str, Any]) -> None:
        self.config = config
        self.versions = versions
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        """Record a validation error."""
        self.errors.append(message)

    def warn(self, message: str) -> None:
        """Record a validation warning."""
        self.warnings.append(message)

    def validate(self) -> bool:
        """Run all validators. Returns True if no errors."""
        self._validate_schema()
        self._validate_networks()
        self._validate_node_addresses()
        self._validate_service_addresses()
        self._validate_gpu_consistency()
        self._validate_models()
        self._validate_components()
        self._validate_storage()
        self._validate_cluster()
        self._validate_subscription()
        self._validate_service_names()
        self._validate_versions()
        self._validate_infrastructure_provider()
        return len(self.errors) == 0

    def _validate_infrastructure_provider(self) -> None:
        """Validate infrastructure provider selection."""
        infra = self.config.get("infrastructure", {})
        provider = infra.get("provider", "proxmox")
        valid_providers = [
            "proxmox", "vsphere", "hyperv", "aws", "azure", "gcp", "bare_metal"
        ]
        if provider == "kubernetes":
            self.error(
                "infrastructure.provider: kubernetes is planned but not yet "
                "implemented in this version of Viceroy. "
                "See docs/deployment/kubernetes.md for the implementation roadmap "
                "and how to contribute. "
                "Supported providers: proxmox, vsphere, hyperv, aws, azure, gcp, bare_metal"
            )
        elif provider not in valid_providers:
            self.error(
                f"infrastructure.provider: unknown provider {provider!r}. "
                f"Supported: {', '.join(valid_providers)}"
            )

    def _validate_schema(self) -> None:
        """Validate required top-level keys exist."""
        required_keys = ["viceroy", "infrastructure", "network"]
        for key in required_keys:
            if key not in self.config:
                self.error(f"Missing required top-level key: {key}")

        viceroy = self.config.get("viceroy", {})
        if not viceroy.get("name"):
            self.error("viceroy.name is required")
        if not viceroy.get("domain"):
            self.error("viceroy.domain is required")

        valid_models = [
            "single-node", "multi-node",
            "apple-silicon-standalone", "apple-silicon-hybrid",
        ]
        model = viceroy.get("deployment_model", "")
        if model and model not in valid_models:
            self.error(
                f"viceroy.deployment_model: invalid value {model!r}. "
                f"Valid: {', '.join(valid_models)}"
            )

    def _validate_networks(self) -> None:
        """Validate network CIDRs are valid and non-overlapping."""
        network_config = self.config.get("network", {})
        networks: dict[str, ipaddress.IPv4Network] = {}

        for section in ["management", "services", "agents"]:
            net_def = network_config.get(section, {})
            cidr = net_def.get("cidr")
            if not cidr:
                self.error(f"network.{section}.cidr is required")
                continue

            try:
                net = ipaddress.IPv4Network(cidr, strict=False)
                networks[section] = net
            except (ValueError, ipaddress.AddressValueError) as exc:
                self.error(f"network.{section}.cidr: invalid CIDR {cidr!r}: {exc}")
                continue

            gateway = net_def.get("gateway")
            if gateway:
                try:
                    gw_addr = ipaddress.IPv4Address(gateway)
                    if gw_addr not in net:
                        self.error(
                            f"network.{section}.gateway: {gateway} is not "
                            f"within {cidr}"
                        )
                except ValueError as exc:
                    self.error(
                        f"network.{section}.gateway: invalid address "
                        f"{gateway!r}: {exc}"
                    )

        # Check for overlaps
        sections = list(networks.keys())
        for i, name_a in enumerate(sections):
            for name_b in sections[i + 1:]:
                if networks[name_a].overlaps(networks[name_b]):
                    self.error(
                        f"network.{name_a} ({networks[name_a]}) overlaps "
                        f"with network.{name_b} ({networks[name_b]})"
                    )

    def _validate_node_addresses(self) -> None:
        """Validate node addresses are within management CIDR."""
        network_config = self.config.get("network", {})
        mgmt_cidr = network_config.get("management", {}).get("cidr")
        if not mgmt_cidr:
            return

        try:
            mgmt_net = ipaddress.IPv4Network(mgmt_cidr, strict=False)
        except ValueError:
            return  # Already reported in _validate_networks

        infra = self.config.get("infrastructure", {})
        nodes = infra.get("proxmox", {}).get("nodes", [])
        primary_count = 0

        for node in nodes:
            addr = node.get("address")
            if not addr:
                self.error(f"Node {node.get('name', '?')}: address is required")
                continue

            try:
                ip = ipaddress.IPv4Address(addr)
                if ip not in mgmt_net:
                    self.error(
                        f"Node {node['name']}: address {addr} is not within "
                        f"management CIDR {mgmt_cidr}"
                    )
            except ValueError as exc:
                self.error(
                    f"Node {node.get('name', '?')}: invalid address "
                    f"{addr!r}: {exc}"
                )

            if node.get("role") == "primary":
                primary_count += 1

        if nodes and primary_count != 1:
            self.error(
                f"Exactly one node must have role: primary. "
                f"Found {primary_count}"
            )

    def _validate_service_addresses(self) -> None:
        """Validate service IPs are within appropriate VLANs."""
        network_config = self.config.get("network", {})
        services_config = self.config.get("services", {})

        mgmt_cidr = network_config.get("management", {}).get("cidr")
        svc_cidr = network_config.get("services", {}).get("cidr")

        mgmt_services = {"minio", "pbs", "dns", "tailscale"}

        for svc_name, svc_def in services_config.items():
            if not isinstance(svc_def, dict):
                continue
            ip = svc_def.get("ip")
            if not ip:
                continue

            try:
                addr = ipaddress.IPv4Address(ip)
            except ValueError as exc:
                self.error(f"services.{svc_name}.ip: invalid address {ip!r}: {exc}")
                continue

            if svc_name in mgmt_services:
                if mgmt_cidr:
                    try:
                        net = ipaddress.IPv4Network(mgmt_cidr, strict=False)
                        if addr not in net:
                            self.error(
                                f"services.{svc_name}.ip: {ip} is not within "
                                f"management CIDR {mgmt_cidr}"
                            )
                    except ValueError:
                        pass
            else:
                if svc_cidr:
                    try:
                        net = ipaddress.IPv4Network(svc_cidr, strict=False)
                        if addr not in net:
                            self.error(
                                f"services.{svc_name}.ip: {ip} is not within "
                                f"services CIDR {svc_cidr}"
                            )
                    except ValueError:
                        pass

    def _validate_gpu_consistency(self) -> None:
        """Validate GPU configuration consistency."""
        hardware = self.config.get("hardware", {})
        gpu = hardware.get("gpu", {})
        vendor = gpu.get("vendor", "none")

        if vendor == "none":
            return

        infra = self.config.get("infrastructure", {})
        nodes = infra.get("proxmox", {}).get("nodes", [])
        gpu_nodes = [n for n in nodes if n.get("gpu", False)]

        if not gpu_nodes:
            self.error(
                "hardware.gpu.vendor is set to {vendor!r} but no nodes have "
                "gpu: true"
            )

    def _validate_models(self) -> None:
        """Validate model VRAM requirements against available VRAM."""
        hardware = self.config.get("hardware", {})
        vram_gb = hardware.get("gpu", {}).get("vram_gb", 0)

        gateway = self.config.get("gateway", {})
        models = gateway.get("models", {}).get("pull_on_setup", [])

        # Approximate VRAM requirements (GB) by parameter count indicator
        vram_estimates: dict[str, float] = {
            "1b": 1.0, "3b": 2.0, "7b": 4.5, "8b": 5.0,
            "13b": 8.0, "14b": 9.0, "32b": 20.0, "34b": 22.0,
            "70b": 40.0, "72b": 45.0,
        }

        for model_name in models:
            name_lower = model_name.lower()
            for size_key, vram_needed in vram_estimates.items():
                if f":{size_key}" in name_lower or f"-{size_key}" in name_lower:
                    if vram_needed > vram_gb:
                        self.error(
                            f"Model {model_name!r} requires approximately "
                            f"{vram_needed}GB VRAM but only {vram_gb}GB is "
                            f"configured in hardware.gpu.vram_gb"
                        )
                    break

    def _validate_components(self) -> None:
        """Validate component dependency rules."""
        components = self.config.get("components", {})

        # CI requires version control
        ci = components.get("ci", {})
        vcs = components.get("version_control", {})
        if ci.get("mode") == "internal" and vcs.get("mode") == "disabled":
            self.error(
                "components.ci.mode is 'internal' but components.version_control "
                "is disabled. Woodpecker CI requires a Git repository."
            )

        # Auth cannot be disabled
        auth = components.get("auth", {})
        if auth.get("mode") == "disabled":
            self.error("components.auth cannot be disabled. All services require authentication.")

    def _validate_storage(self) -> None:
        """Validate storage pool configuration."""
        infra = self.config.get("infrastructure", {})
        pools = infra.get("proxmox", {}).get("storage", {}).get("pools", [])

        pool_ids = [p.get("id") for p in pools if p.get("id")]
        if len(pool_ids) != len(set(pool_ids)):
            self.error("Storage pool IDs must be unique")

        # Validate defaults reference valid pools
        defaults = infra.get("proxmox", {}).get("storage", {}).get("defaults", {})
        for key, pool_id in defaults.items():
            if pool_id and pool_id not in pool_ids:
                self.error(
                    f"infrastructure.proxmox.storage.defaults.{key}: "
                    f"references unknown pool {pool_id!r}"
                )

    def _validate_cluster(self) -> None:
        """Validate cluster configuration."""
        infra = self.config.get("infrastructure", {})
        proxmox = infra.get("proxmox", {})
        cluster = proxmox.get("cluster", {})

        if not cluster.get("enabled", False):
            return

        nodes = proxmox.get("nodes", [])
        if len(nodes) == 2:
            quorum = cluster.get("quorum", {})
            if quorum.get("type") != "qdevice":
                self.warn(
                    "Two-node cluster without a qdevice has split-brain risk. "
                    "See ADR-010-cluster-quorum.md"
                )

    def _validate_subscription(self) -> None:
        """Validate subscription key requirement."""
        infra = self.config.get("infrastructure", {})
        sub = infra.get("proxmox", {}).get("subscription", {})

        if sub.get("enterprise", False):
            key = sub.get("key", "")
            if not key:
                self.error(
                    "infrastructure.proxmox.subscription.enterprise is true "
                    "but no subscription key is configured"
                )

    def _validate_service_names(self) -> None:
        """Validate no duplicate service hostnames."""
        services = self.config.get("services", {})
        hostnames: dict[str, str] = {}

        for svc_name, svc_def in services.items():
            if not isinstance(svc_def, dict):
                continue
            hostname = svc_def.get("hostname", svc_name)
            if hostname in hostnames:
                self.error(
                    f"Duplicate hostname {hostname!r}: used by both "
                    f"{hostnames[hostname]} and {svc_name}"
                )
            hostnames[hostname] = svc_name

    def _validate_versions(self) -> None:
        """Validate version override keys exist in versions.yml."""
        overrides = self.config.get("version_overrides", {})
        if not overrides:
            return

        def _check_keys(override_dict: dict, version_dict: dict, path: str) -> None:
            for key, value in override_dict.items():
                if key not in version_dict:
                    self.warn(
                        f"version_overrides.{path}.{key}: key does not exist "
                        f"in versions.yml"
                    )
                elif isinstance(value, dict) and isinstance(version_dict[key], dict):
                    _check_keys(value, version_dict[key], f"{path}.{key}")

        for section, values in overrides.items():
            if section not in self.versions:
                self.warn(
                    f"version_overrides.{section}: section does not exist "
                    f"in versions.yml"
                )
            elif isinstance(values, dict):
                _check_keys(values, self.versions[section], section)


def main() -> None:
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Validate Viceroy configuration")
    parser.add_argument(
        "--config", "-c",
        default="config.yml",
        help="Path to config.yml (default: config.yml)",
    )
    parser.add_argument(
        "--versions",
        default=None,
        help="Path to versions.yml (default: sibling of config)",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"ERROR: Configuration file not found: {config_path}", file=sys.stderr)
        sys.exit(2)

    versions_path = Path(args.versions) if args.versions else config_path.parent / "versions.yml"
    if not versions_path.exists():
        print(f"ERROR: Versions file not found: {versions_path}", file=sys.stderr)
        sys.exit(2)

    try:
        config = load_raw(config_path)
        versions = load_raw(versions_path)
    except Exception as exc:
        print(f"ERROR: Failed to parse configuration: {exc}", file=sys.stderr)
        sys.exit(2)

    validator = ConfigValidator(config, versions)
    valid = validator.validate()

    for warning in validator.warnings:
        print(f"  ⚠ {warning}")

    for error in validator.errors:
        print(f"  ✗ {error}")

    if valid:
        print("✓ Validation passed")
        if validator.warnings:
            print(f"  ({len(validator.warnings)} warning(s))")
        sys.exit(0)
    else:
        print(f"✗ Validation failed: {len(validator.errors)} error(s)")
        sys.exit(1)


if __name__ == "__main__":
    main()
