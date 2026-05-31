#!/usr/bin/env python3
"""Viceroy Snapshot Restore — restores a workspace from backup.

Supports restoring from local snapshots (ZFS), Proxmox Backup Server,
or archived storage tiers.
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


def restore_from_tier(
    task_id: str,
    source_tier: str,
    target_tier: str,
    config_path: str,
) -> bool:
    """Restore a workspace from an archive tier to an active tier.

    Args:
        task_id: Workspace task ID.
        source_tier: Source storage tier name.
        target_tier: Target storage tier name.
        config_path: Path to Viceroy config.

    Returns:
        True if restore was successful.
    """
    sys.path.insert(0, str(Path(__file__).parent))
    from config import load

    runtime = load(config_path)
    source = runtime.tiers.get(source_tier)
    target = runtime.tiers.get(target_tier)

    if source is None:
        logger.error("Source tier '%s' not found", source_tier)
        return False
    if target is None:
        logger.error("Target tier '%s' not found", target_tier)
        return False

    if not source.exists(task_id):
        logger.error("Workspace %s not found in tier '%s'", task_id, source_tier)
        return False

    # Create temp directory for intermediate storage
    import tempfile

    with tempfile.TemporaryDirectory(prefix="viceroy-restore-") as tmpdir:
        tmp_path = Path(tmpdir) / task_id

        # Retrieve from source
        logger.info("Retrieving %s from tier '%s'...", task_id, source_tier)
        if not source.retrieve(task_id, tmp_path):
            logger.error("Failed to retrieve from source tier")
            return False

        # Store in target
        logger.info("Storing %s in tier '%s'...", task_id, target_tier)
        location = target.store(task_id, tmp_path)
        if not location:
            logger.error("Failed to store in target tier")
            return False

    # Update database
    runtime.repository.update(
        task_id,
        tier=target_tier,
        updated_at=datetime.utcnow(),
    )

    logger.info(
        "Restored workspace %s from '%s' to '%s'",
        task_id, source_tier, target_tier,
    )
    return True


def restore_from_zfs_snapshot(
    dataset: str,
    snapshot_name: str,
    target_path: str,
) -> bool:
    """Restore from a ZFS snapshot.

    Args:
        dataset: ZFS dataset name.
        snapshot_name: Snapshot name.
        target_path: Path to restore to.

    Returns:
        True if restore was successful.
    """
    snapshot_full = f"{dataset}@{snapshot_name}"

    # Check snapshot exists
    result = subprocess.run(
        ["zfs", "list", "-t", "snapshot", snapshot_full],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.error("Snapshot %s not found", snapshot_full)
        return False

    # Clone snapshot to temporary dataset
    clone_dataset = f"{dataset}/restore-{snapshot_name}"
    result = subprocess.run(
        ["zfs", "clone", snapshot_full, clone_dataset],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.error("Failed to clone snapshot: %s", result.stderr)
        return False

    # Get mount point
    result = subprocess.run(
        ["zfs", "get", "-H", "-o", "value", "mountpoint", clone_dataset],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        mount_point = result.stdout.strip()
        logger.info("Snapshot restored to %s", mount_point)
    else:
        logger.warning("Could not determine mount point for %s", clone_dataset)

    return True


def restore_from_pbs(
    pbs_host: str,
    datastore: str,
    backup_id: str,
    target_path: str,
    pbs_fingerprint: str = "",
) -> bool:
    """Restore from Proxmox Backup Server.

    Args:
        pbs_host: PBS server hostname or IP.
        datastore: PBS datastore name.
        backup_id: Backup ID to restore.
        target_path: Path to restore to.
        pbs_fingerprint: Optional PBS server fingerprint.

    Returns:
        True if restore was successful.
    """
    import os

    pbs_password = os.environ.get("PBS_PASSWORD")
    if not pbs_password:
        logger.error("PBS_PASSWORD environment variable is required")
        return False

    cmd = [
        "proxmox-backup-client", "restore",
        f"--repository", f"root@pam@{pbs_host}:{datastore}",
        backup_id, "root.pxar", target_path,
    ]

    if pbs_fingerprint:
        cmd.extend(["--fingerprint", pbs_fingerprint])

    env = os.environ.copy()
    env["PBS_PASSWORD"] = pbs_password

    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if result.returncode != 0:
        logger.error("PBS restore failed: %s", result.stderr)
        return False

    logger.info("Restored from PBS: %s to %s", backup_id, target_path)
    return True


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Restore a Viceroy workspace")
    subparsers = parser.add_subparsers(dest="source", help="Restore source")

    # Tier restore
    tier_parser = subparsers.add_parser("tier", help="Restore from storage tier")
    tier_parser.add_argument("task_id", help="Workspace task ID")
    tier_parser.add_argument("--from-tier", required=True, help="Source tier")
    tier_parser.add_argument("--to-tier", required=True, help="Target tier")
    tier_parser.add_argument("--config", required=True, help="Config file path")

    # ZFS restore
    zfs_parser = subparsers.add_parser("zfs", help="Restore from ZFS snapshot")
    zfs_parser.add_argument("--dataset", required=True, help="ZFS dataset")
    zfs_parser.add_argument("--snapshot", required=True, help="Snapshot name")
    zfs_parser.add_argument("--target", required=True, help="Target path")

    # PBS restore
    pbs_parser = subparsers.add_parser("pbs", help="Restore from PBS")
    pbs_parser.add_argument("--host", required=True, help="PBS host")
    pbs_parser.add_argument("--datastore", required=True, help="PBS datastore")
    pbs_parser.add_argument("--backup-id", required=True, help="Backup ID")
    pbs_parser.add_argument("--target", required=True, help="Target path")
    pbs_parser.add_argument("--fingerprint", default="", help="PBS fingerprint")

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    if args.source == "tier":
        success = restore_from_tier(
            task_id=args.task_id,
            source_tier=args.from_tier,
            target_tier=args.to_tier,
            config_path=args.config,
        )
    elif args.source == "zfs":
        success = restore_from_zfs_snapshot(
            dataset=args.dataset,
            snapshot_name=args.snapshot,
            target_path=args.target,
        )
    elif args.source == "pbs":
        success = restore_from_pbs(
            pbs_host=args.host,
            datastore=args.datastore,
            backup_id=args.backup_id,
            target_path=args.target,
            pbs_fingerprint=args.fingerprint,
        )
    else:
        parser.print_help()
        sys.exit(2)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
