#!/usr/bin/env python3
"""Viceroy NetBoot — BMC Power Management.

Controls server power state via IPMI/Redfish for automated provisioning.
Supports PXE boot selection on next boot.
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from typing import Any

logger = logging.getLogger(__name__)


def ipmi_power(
    bmc_host: str,
    bmc_user: str,
    bmc_password: str,
    action: str,
) -> bool:
    """Control server power via IPMI.

    Args:
        bmc_host: BMC IP address or hostname.
        bmc_user: IPMI username.
        bmc_password: IPMI password.
        action: Power action (on, off, reset, cycle, status, pxe).

    Returns:
        True if command succeeded.
    """
    if action == "pxe":
        # Set next boot to PXE
        result = subprocess.run(
            [
                "ipmitool",
                "-I", "lanplus",
                "-H", bmc_host,
                "-U", bmc_user,
                "-P", bmc_password,
                "chassis", "bootdev", "pxe",
            ],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            logger.error("Failed to set PXE boot: %s", result.stderr)
            return False
        logger.info("Set PXE boot on next restart for %s", bmc_host)

        # Power cycle to trigger PXE boot
        result = subprocess.run(
            [
                "ipmitool", "-I", "lanplus",
                "-H", bmc_host,
                "-U", bmc_user,
                "-P", bmc_password,
                "chassis", "power", "cycle",
            ],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            logger.error("Failed to power cycle: %s", result.stderr)
            return False
        logger.info("Power cycled %s", bmc_host)
        return True

    # Standard power commands
    result = subprocess.run(
        [
            "ipmitool", "-I", "lanplus",
            "-H", bmc_host,
            "-U", bmc_user,
            "-P", bmc_password,
            "chassis", "power", action,
        ],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        logger.error("Power %s failed for %s: %s", action, bmc_host, result.stderr)
        return False

    if action == "status":
        logger.info("Power status for %s: %s", bmc_host, result.stdout.strip())
    else:
        logger.info("Power %s successful for %s", action, bmc_host)

    return True


def redfish_power(
    bmc_host: str,
    bmc_user: str,
    bmc_password: str,
    action: str,
) -> bool:
    """Control server power via Redfish API.

    Args:
        bmc_host: BMC IP address or hostname.
        bmc_user: Redfish username.
        bmc_password: Redfish password.
        action: Power action (on, off, reset, pxe).

    Returns:
        True if command succeeded.
    """
    try:
        import httpx
    except ImportError as exc:
        raise ImportError(
            "httpx is required for Redfish power management. "
            "Install it with: pip install httpx"
        ) from exc

    base_url = f"https://{bmc_host}"
    auth = (bmc_user, bmc_password)

    action_map = {
        "on": "On",
        "off": "ForceOff",
        "reset": "ForceRestart",
    }

    if action == "pxe":
        # Set boot override to PXE
        resp = httpx.patch(
            f"{base_url}/redfish/v1/Systems/1",
            json={
                "Boot": {
                    "BootSourceOverrideTarget": "Pxe",
                    "BootSourceOverrideEnabled": "Once",
                }
            },
            auth=auth,
            verify=False,
            timeout=30.0,
        )
        if resp.status_code not in (200, 204):
            logger.error("Failed to set PXE boot: %d %s", resp.status_code, resp.text)
            return False
        logger.info("Set PXE boot override for %s", bmc_host)

        # Restart
        reset_type = "ForceRestart"
    elif action in action_map:
        reset_type = action_map[action]
    else:
        logger.error("Unknown action: %s", action)
        return False

    resp = httpx.post(
        f"{base_url}/redfish/v1/Systems/1/Actions/ComputerSystem.Reset",
        json={"ResetType": reset_type},
        auth=auth,
        verify=False,
        timeout=30.0,
    )
    if resp.status_code not in (200, 204):
        logger.error("Power action failed: %d %s", resp.status_code, resp.text)
        return False

    logger.info("Power action '%s' successful for %s", action, bmc_host)
    return True


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="BMC power management")
    parser.add_argument("--host", required=True, help="BMC host address")
    parser.add_argument("--user", required=True, help="BMC username")
    parser.add_argument("--protocol", choices=["ipmi", "redfish"], default="ipmi")
    parser.add_argument(
        "action",
        choices=["on", "off", "reset", "cycle", "status", "pxe"],
        help="Power action",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    import os

    bmc_password = os.environ.get("BMC_PASSWORD")
    if not bmc_password:
        logger.error("BMC_PASSWORD environment variable is required")
        sys.exit(2)

    if args.protocol == "ipmi":
        success = ipmi_power(args.host, args.user, bmc_password, args.action)
    else:
        success = redfish_power(args.host, args.user, bmc_password, args.action)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
