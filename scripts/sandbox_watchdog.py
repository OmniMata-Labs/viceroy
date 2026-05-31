#!/usr/bin/env python3
"""Viceroy sandbox watchdog — expires stale sandboxes.

Runs as a systemd timer every 60 seconds. Queries the workspace database
for sandboxes that have exceeded their TTL and destroys them.
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from models import WorkspaceStatus

logger = logging.getLogger(__name__)


def run_watchdog(
    db_config: dict[str, Any],
    max_ttl_minutes: int,
    proxmox_host: str,
    proxmox_node: str,
    workspace_root: str,
    pushgateway_url: str = "",
) -> dict[str, int]:
    """Check for and destroy expired sandboxes.

    Returns:
        Dict with counts: active, expired, errors.
    """
    import providers.database  # noqa: F401
    from providers.registry import get_database_provider

    provider_name = db_config.get("provider", "sqlite")
    DbClass = get_database_provider(provider_name)
    repo = DbClass(db_config.get("config", {"path": "/var/lib/viceroy/workspaces.db"}))
    repo.initialize()

    # Query running workspaces
    running = repo.query(status=WorkspaceStatus.running)
    now = datetime.utcnow()
    cutoff = now - timedelta(minutes=max_ttl_minutes)

    active_count = 0
    expired_count = 0
    error_count = 0

    for workspace in running:
        if workspace.created_at < cutoff:
            logger.info(
                "Sandbox %s expired (created %s, TTL %d min)",
                workspace.task_id,
                workspace.created_at.isoformat(),
                max_ttl_minutes,
            )
            try:
                result = subprocess.run(
                    [
                        sys.executable, "-m", "sandbox_destroy",
                        workspace.task_id,
                        "--proxmox-host", proxmox_host,
                        "--proxmox-node", proxmox_node,
                        "--workspace-root", workspace_root,
                        "--db-provider", db_config.get("provider", "sqlite"),
                        "--db-path", db_config.get("config", {}).get(
                            "path", "/var/lib/viceroy/workspaces.db"
                        ),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if result.returncode == 0:
                    expired_count += 1
                else:
                    logger.error(
                        "Failed to destroy sandbox %s: %s",
                        workspace.task_id, result.stderr,
                    )
                    error_count += 1
            except subprocess.TimeoutExpired:
                logger.error("Timeout destroying sandbox %s", workspace.task_id)
                error_count += 1
        else:
            active_count += 1

    stats = {
        "active": active_count,
        "expired": expired_count,
        "errors": error_count,
    }

    # Emit metrics
    _emit_metrics(stats, pushgateway_url)

    logger.info(
        "Watchdog complete: %d active, %d expired, %d errors",
        active_count, expired_count, error_count,
    )

    return stats


def _emit_metrics(stats: dict[str, int], pushgateway_url: str) -> None:
    """Write metrics for node_exporter textfile collector and pushgateway."""
    # Write textfile for node_exporter
    textfile_dir = Path("/var/lib/prometheus/node-exporter")
    if textfile_dir.exists():
        metrics_content = (
            "# HELP viceroy_sandboxes_active Active sandbox count\n"
            "# TYPE viceroy_sandboxes_active gauge\n"
            f"viceroy_sandboxes_active {stats['active']}\n"
            "# HELP viceroy_sandboxes_expired_total Expired sandboxes destroyed\n"
            "# TYPE viceroy_sandboxes_expired_total counter\n"
            f"viceroy_sandboxes_expired_total {stats['expired']}\n"
            "# HELP viceroy_sandbox_errors_total Sandbox destruction errors\n"
            "# TYPE viceroy_sandbox_errors_total counter\n"
            f"viceroy_sandbox_errors_total {stats['errors']}\n"
        )
        (textfile_dir / "viceroy_sandbox.prom").write_text(metrics_content)

    # Push to pushgateway if configured
    if pushgateway_url:
        try:
            import httpx

            metrics = (
                f"viceroy_sandboxes_active {stats['active']}\n"
                f"viceroy_sandboxes_expired_total {stats['expired']}\n"
            )
            httpx.post(
                f"{pushgateway_url}/metrics/job/sandbox_watchdog",
                content=metrics,
                headers={"Content-Type": "text/plain"},
                timeout=5.0,
            )
        except Exception as exc:
            logger.warning("Failed to push metrics: %s", exc)


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Viceroy sandbox watchdog")
    parser.add_argument("--max-ttl", type=int, default=480, help="Max TTL in minutes")
    parser.add_argument("--proxmox-host", required=True)
    parser.add_argument("--proxmox-node", default="pve01")
    parser.add_argument("--workspace-root", default="/var/lib/viceroy/workspaces")
    parser.add_argument("--db-provider", default="sqlite")
    parser.add_argument("--db-path", default="/var/lib/viceroy/workspaces.db")
    parser.add_argument("--pushgateway", default="")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    stats = run_watchdog(
        db_config={
            "provider": args.db_provider,
            "config": {"path": args.db_path},
        },
        max_ttl_minutes=args.max_ttl,
        proxmox_host=args.proxmox_host,
        proxmox_node=args.proxmox_node,
        workspace_root=args.workspace_root,
        pushgateway_url=args.pushgateway,
    )

    sys.exit(0 if stats["errors"] == 0 else 1)


if __name__ == "__main__":
    main()
