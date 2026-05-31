#!/usr/bin/env python3
"""Viceroy sandbox creation — provisions an LXC container for agent tasks.

Creates an unprivileged Proxmox LXC container with network isolation,
bind-mounts for workspace I/O, and registers the workspace in the database.

Outputs connection details as JSON to stdout.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def create_sandbox(
    proxmox_config: dict[str, Any],
    profile: dict[str, Any],
    workspace_root: Path,
    db_config: dict[str, Any],
    input_files: list[str] | None = None,
) -> dict[str, Any]:
    """Create a new sandbox LXC container.

    Args:
        proxmox_config: Proxmox API connection details.
        profile: Sandbox profile (cpu, memory, network policy).
        workspace_root: Root directory for workspace data.
        db_config: Workspace database configuration.
        input_files: Optional list of input files to mount.

    Returns:
        Connection details dict with task_id, hostname, ip, etc.
    """
    try:
        from proxmoxer import ProxmoxAPI
    except ImportError as exc:
        raise ImportError(
            "proxmoxer is required for sandbox management. "
            "Install it with: pip install proxmoxer"
        ) from exc

    task_id = str(uuid.uuid4())
    workspace_dir = workspace_root / task_id
    output_dir = workspace_dir / "output"
    input_dir = workspace_dir / "input"
    meta_dir = workspace_dir / "meta"

    # Create directory structure
    output_dir.mkdir(parents=True, exist_ok=True)
    input_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)

    # Write metadata
    meta = {
        "task_id": task_id,
        "created_at": datetime.utcnow().isoformat(),
        "profile": profile,
    }
    (meta_dir / "task.json").write_text(json.dumps(meta, indent=2))

    # Connect to Proxmox API
    proxmox = ProxmoxAPI(
        proxmox_config["host"],
        user=proxmox_config.get("user", "root@pam"),
        password=proxmox_config.get("password", ""),
        token_name=proxmox_config.get("token_name"),
        token_value=proxmox_config.get("token_value"),
        verify_ssl=proxmox_config.get("verify_ssl", False),
    )

    node = proxmox_config.get("node", "pve01")
    cpu = profile.get("cpu", 2)
    memory = profile.get("memory_mb", 2048)
    disk_gb = profile.get("disk_gb", 20)

    # Find next available VMID
    vmid = proxmox.cluster.nextid.get()

    # Create LXC container
    proxmox.nodes(node).lxc.create(
        vmid=vmid,
        hostname=f"sandbox-{task_id[:8]}",
        ostemplate="local:vztmpl/ubuntu-24.04-standard_24.04-2_amd64.tar.zst",
        cores=cpu,
        memory=memory,
        rootfs=f"local-lvm:{disk_gb}",
        net0=f"name=eth0,bridge=vmbr2,ip=dhcp",
        unprivileged=1,
        start=1,
        mp0=f"{output_dir},mp=/workspace/output",
        mp1=f"{input_dir},mp=/workspace/input,ro=1",
    )

    logger.info("Created sandbox %s (VMID: %s)", task_id, vmid)

    # Apply network policy
    if profile.get("network_egress", "deny") == "deny":
        allowed = profile.get("allowed_hosts", [])
        _apply_network_policy(proxmox, node, vmid, allowed)

    # Register in workspace database
    _register_workspace(task_id, vmid, profile, db_config)

    result = {
        "task_id": task_id,
        "vmid": vmid,
        "hostname": f"sandbox-{task_id[:8]}",
        "node": node,
        "workspace_dir": str(workspace_dir),
        "output_dir": str(output_dir),
        "input_dir": str(input_dir),
        "status": "running",
    }

    return result


def _apply_network_policy(
    proxmox: Any, node: str, vmid: int, allowed_hosts: list[str]
) -> None:
    """Apply nftables network policy to a sandbox container."""
    # Default deny egress, allow only specified hosts
    rules = [
        "nft add table inet sandbox_filter",
        "nft add chain inet sandbox_filter output { type filter hook output priority 0 \\; policy drop \\; }",
        "nft add rule inet sandbox_filter output ct state established,related accept",
        "nft add rule inet sandbox_filter output oifname lo accept",
        "nft add rule inet sandbox_filter output udp dport 53 accept",
    ]

    for host in allowed_hosts:
        rules.append(
            f"nft add rule inet sandbox_filter output ip daddr {host} accept"
        )

    for rule in rules:
        try:
            proxmox.nodes(node).lxc(vmid).exec.post(command=rule.split())
        except Exception as exc:
            logger.warning("Failed to apply network rule: %s — %s", rule, exc)


def _register_workspace(
    task_id: str,
    vmid: int,
    profile: dict[str, Any],
    db_config: dict[str, Any],
) -> None:
    """Register a new workspace in the database."""
    import providers.database  # noqa: F401
    from providers.registry import get_database_provider
    from models import Workspace, WorkspaceStatus

    provider_name = db_config.get("provider", "sqlite")
    DbClass = get_database_provider(provider_name)
    repo = DbClass(db_config.get("config", {"path": "/var/lib/viceroy/workspaces.db"}))
    repo.initialize()

    workspace = Workspace(
        task_id=task_id,
        status=WorkspaceStatus.running,
        tier="primary",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        sandbox_id=str(vmid),
        metadata={"profile": profile},
    )
    repo.register(workspace)


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Create a Viceroy sandbox")
    parser.add_argument("--proxmox-host", required=True, help="Proxmox API host")
    parser.add_argument("--proxmox-user", default="root@pam", help="Proxmox user")
    parser.add_argument("--proxmox-node", default="pve01", help="Proxmox node name")
    parser.add_argument("--profile", default="default", help="Sandbox profile name")
    parser.add_argument("--workspace-root", default="/var/lib/viceroy/workspaces")
    parser.add_argument("--db-provider", default="sqlite")
    parser.add_argument("--db-path", default="/var/lib/viceroy/workspaces.db")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    # Load profile from config or use defaults
    profiles = {
        "default": {"cpu": 2, "memory_mb": 2048, "network_egress": "deny", "allowed_hosts": []},
        "coding": {"cpu": 4, "memory_mb": 4096, "network_egress": "deny",
                   "allowed_hosts": ["pypi.org", "npmjs.com", "crates.io", "github.com"]},
        "research": {"cpu": 2, "memory_mb": 2048, "network_egress": "allow"},
    }
    profile = profiles.get(args.profile, profiles["default"])

    proxmox_config = {
        "host": args.proxmox_host,
        "user": args.proxmox_user,
        "node": args.proxmox_node,
        "password": "",
    }

    db_config = {
        "provider": args.db_provider,
        "config": {"path": args.db_path},
    }

    result = create_sandbox(
        proxmox_config=proxmox_config,
        profile=profile,
        workspace_root=Path(args.workspace_root),
        db_config=db_config,
    )

    json.dump(result, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
