#!/usr/bin/env python3
"""Viceroy sandbox destruction — tears down an agent sandbox LXC.

Extracts outputs, stops and deletes the container, updates the workspace
database, and emits Prometheus metrics.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def destroy_sandbox(
    task_id: str,
    proxmox_config: dict[str, Any],
    workspace_root: Path,
    db_config: dict[str, Any],
    pushgateway_url: str = "",
) -> bool:
    """Destroy a sandbox container and update records.

    Args:
        task_id: The workspace task ID.
        proxmox_config: Proxmox API connection details.
        workspace_root: Root directory for workspace data.
        db_config: Workspace database configuration.
        pushgateway_url: Optional Prometheus Pushgateway URL.

    Returns:
        True if destruction was successful.
    """
    try:
        from proxmoxer import ProxmoxAPI
    except ImportError as exc:
        raise ImportError(
            "proxmoxer is required for sandbox management. "
            "Install it with: pip install proxmoxer"
        ) from exc

    # Look up workspace in database
    import providers.database  # noqa: F401
    from providers.registry import get_database_provider
    from models import WorkspaceStatus

    provider_name = db_config.get("provider", "sqlite")
    DbClass = get_database_provider(provider_name)
    repo = DbClass(db_config.get("config", {"path": "/var/lib/viceroy/workspaces.db"}))
    repo.initialize()

    workspace = repo.get(task_id)
    if workspace is None:
        logger.error("Workspace %s not found in database", task_id)
        return False

    vmid = workspace.sandbox_id
    if vmid is None:
        logger.error("Workspace %s has no sandbox_id", task_id)
        return False

    vmid = int(vmid)
    node = proxmox_config.get("node", "pve01")

    # Write output metadata
    workspace_dir = workspace_root / task_id
    output_dir = workspace_dir / "output"
    meta_dir = workspace_dir / "meta"

    if output_dir.exists():
        output_files = []
        total_size = 0
        for f in output_dir.rglob("*"):
            if f.is_file():
                size = f.stat().st_size
                output_files.append({
                    "path": str(f.relative_to(output_dir)),
                    "size_bytes": size,
                })
                total_size += size

        meta_dir.mkdir(parents=True, exist_ok=True)
        (meta_dir / "outputs.json").write_text(json.dumps({
            "extracted_at": datetime.utcnow().isoformat(),
            "file_count": len(output_files),
            "total_size_bytes": total_size,
            "files": output_files,
        }, indent=2))

        logger.info(
            "Extracted %d output files (%d bytes) for %s",
            len(output_files), total_size, task_id,
        )

    # Stop and delete LXC
    proxmox = ProxmoxAPI(
        proxmox_config["host"],
        user=proxmox_config.get("user", "root@pam"),
        password=proxmox_config.get("password", ""),
        token_name=proxmox_config.get("token_name"),
        token_value=proxmox_config.get("token_value"),
        verify_ssl=proxmox_config.get("verify_ssl", False),
    )

    try:
        # Stop container
        proxmox.nodes(node).lxc(vmid).status.stop.post()
        logger.info("Stopped LXC %d", vmid)
    except Exception as exc:
        logger.warning("Failed to stop LXC %d: %s", vmid, exc)

    try:
        # Delete container
        proxmox.nodes(node).lxc(vmid).delete()
        logger.info("Deleted LXC %d", vmid)
    except Exception as exc:
        logger.error("Failed to delete LXC %d: %s", vmid, exc)
        return False

    # Update workspace database
    repo.update(
        task_id,
        status=WorkspaceStatus.complete,
        output_size_bytes=total_size if output_dir.exists() else 0,
    )
    logger.info("Updated workspace %s status to complete", task_id)

    # Emit Prometheus metric
    if pushgateway_url:
        _push_metric(pushgateway_url, task_id)

    return True


def _push_metric(pushgateway_url: str, task_id: str) -> None:
    """Push a sandbox destruction metric to Prometheus Pushgateway."""
    try:
        import httpx

        metric = (
            "# HELP viceroy_sandbox_destroyed_total Total sandboxes destroyed\n"
            "# TYPE viceroy_sandbox_destroyed_total counter\n"
            "viceroy_sandbox_destroyed_total 1\n"
        )
        httpx.post(
            f"{pushgateway_url}/metrics/job/sandbox_destroy/instance/{task_id}",
            content=metric,
            headers={"Content-Type": "text/plain"},
            timeout=5.0,
        )
    except Exception as exc:
        logger.warning("Failed to push metric: %s", exc)


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Destroy a Viceroy sandbox")
    parser.add_argument("task_id", help="Workspace task ID to destroy")
    parser.add_argument("--proxmox-host", required=True, help="Proxmox API host")
    parser.add_argument("--proxmox-user", default="root@pam")
    parser.add_argument("--proxmox-node", default="pve01")
    parser.add_argument("--workspace-root", default="/var/lib/viceroy/workspaces")
    parser.add_argument("--db-provider", default="sqlite")
    parser.add_argument("--db-path", default="/var/lib/viceroy/workspaces.db")
    parser.add_argument("--pushgateway", default="", help="Pushgateway URL")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    success = destroy_sandbox(
        task_id=args.task_id,
        proxmox_config={
            "host": args.proxmox_host,
            "user": args.proxmox_user,
            "node": args.proxmox_node,
            "password": "",
        },
        workspace_root=Path(args.workspace_root),
        db_config={
            "provider": args.db_provider,
            "config": {"path": args.db_path},
        },
        pushgateway_url=args.pushgateway,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
