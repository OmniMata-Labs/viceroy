#!/usr/bin/env python3
"""Viceroy NetBoot — Wait for nodes to complete provisioning.

Polls nodes via SSH until they are accessible and meet readiness criteria,
or until a timeout is reached.
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import time
from typing import Any

logger = logging.getLogger(__name__)


def wait_for_nodes(
    nodes: list[dict[str, str]],
    timeout: int = 900,
    ssh_user: str = "ubuntu",
    ssh_key: str = "",
) -> dict[str, bool]:
    """Wait for a list of nodes to become accessible via SSH.

    Args:
        nodes: List of dicts with 'hostname' and 'ip' keys.
        timeout: Maximum seconds to wait for all nodes.
        ssh_user: SSH username to connect as.
        ssh_key: Path to SSH private key.

    Returns:
        Dict mapping hostname to True (ready) or False (timeout).
    """
    results: dict[str, bool] = {n["hostname"]: False for n in nodes}
    deadline = time.time() + timeout

    logger.info("Waiting for %d node(s) to come online...", len(nodes))

    while time.time() < deadline:
        pending = [n for n in nodes if not results[n["hostname"]]]
        if not pending:
            break

        for node in pending:
            if _check_node_ready(node["ip"], ssh_user, ssh_key):
                results[node["hostname"]] = True
                logger.info(
                    "Node %s (%s) is ready", node["hostname"], node["ip"]
                )

        if all(results.values()):
            break

        remaining = sum(1 for v in results.values() if not v)
        logger.info(
            "Waiting for %d more node(s)... (%.0f seconds remaining)",
            remaining, deadline - time.time(),
        )
        time.sleep(15)

    # Report results
    for hostname, ready in results.items():
        if not ready:
            logger.error("Node %s did not come online within timeout", hostname)

    return results


def _check_node_ready(ip: str, user: str, ssh_key: str) -> bool:
    """Check if a node is accessible and ready via SSH."""
    ssh_cmd = [
        "ssh",
        "-o", "ConnectTimeout=5",
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
    ]

    if ssh_key:
        ssh_cmd.extend(["-i", ssh_key])

    ssh_cmd.extend([
        f"{user}@{ip}",
        "cat /etc/os-release && uptime",
    ])

    result = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=15)
    return result.returncode == 0


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Wait for nodes to complete provisioning"
    )
    parser.add_argument(
        "--nodes", required=True,
        help="Comma-separated list of hostname:ip pairs",
    )
    parser.add_argument("--timeout", type=int, default=900, help="Timeout in seconds")
    parser.add_argument("--ssh-user", default="ubuntu")
    parser.add_argument("--ssh-key", default="")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    # Parse node list
    nodes = []
    for entry in args.nodes.split(","):
        parts = entry.strip().split(":")
        if len(parts) != 2:
            logger.error("Invalid node format: %s (expected hostname:ip)", entry)
            sys.exit(2)
        nodes.append({"hostname": parts[0], "ip": parts[1]})

    results = wait_for_nodes(
        nodes=nodes,
        timeout=args.timeout,
        ssh_user=args.ssh_user,
        ssh_key=args.ssh_key,
    )

    if all(results.values()):
        logger.info("All %d nodes are ready", len(results))
        sys.exit(0)
    else:
        failed = [h for h, r in results.items() if not r]
        logger.error("Nodes not ready: %s", ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
