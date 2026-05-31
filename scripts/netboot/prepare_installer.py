#!/usr/bin/env python3
"""Viceroy NetBoot — Prepare installer files.

Downloads Ubuntu Server ISO, extracts kernel and initrd for PXE boot,
and stages installer files for the HTTP server.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_ISO_URL = (
    "https://releases.ubuntu.com/24.04/"
    "ubuntu-24.04-live-server-amd64.iso"
)


def download_iso(url: str, dest: Path, sha256: str = "") -> bool:
    """Download the Ubuntu Server ISO if not already present.

    Args:
        url: URL to download from.
        dest: Destination file path.
        sha256: Expected SHA-256 hash (optional).

    Returns:
        True if download succeeded or file already exists with correct hash.
    """
    if dest.exists():
        if sha256:
            actual = _sha256sum(dest)
            if actual == sha256:
                logger.info("ISO already downloaded and verified: %s", dest)
                return True
            logger.warning("ISO hash mismatch, re-downloading")
        else:
            logger.info("ISO already exists: %s", dest)
            return True

    dest.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading ISO from %s...", url)

    result = subprocess.run(
        ["curl", "-L", "-o", str(dest), "--progress-bar", url],
        check=False,
    )
    if result.returncode != 0:
        logger.error("Failed to download ISO")
        return False

    if sha256:
        actual = _sha256sum(dest)
        if actual != sha256:
            logger.error("SHA-256 mismatch: expected %s, got %s", sha256, actual)
            dest.unlink()
            return False

    logger.info("ISO downloaded: %s", dest)
    return True


def extract_pxe_files(iso_path: Path, tftp_dir: Path, http_dir: Path) -> bool:
    """Extract kernel, initrd, and filesystem from ISO.

    Args:
        iso_path: Path to the ISO file.
        tftp_dir: TFTP server root directory.
        http_dir: HTTP server root directory.

    Returns:
        True if extraction was successful.
    """
    tftp_dir.mkdir(parents=True, exist_ok=True)
    http_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="viceroy-iso-") as tmpdir:
        mount_point = Path(tmpdir) / "iso"
        mount_point.mkdir()

        # Mount ISO (macOS uses different mount command)
        if sys.platform == "darwin":
            result = subprocess.run(
                ["hdiutil", "attach", "-mountpoint", str(mount_point),
                 "-nobrowse", "-readonly", str(iso_path)],
                capture_output=True, text=True,
            )
        else:
            result = subprocess.run(
                ["mount", "-o", "loop,ro", str(iso_path), str(mount_point)],
                capture_output=True, text=True,
            )

        if result.returncode != 0:
            logger.error("Failed to mount ISO: %s", result.stderr)
            return False

        try:
            # Extract kernel and initrd for TFTP
            casper = mount_point / "casper"
            if casper.exists():
                for name in ("vmlinuz", "initrd"):
                    src = casper / name
                    if src.exists():
                        dst = tftp_dir / name
                        shutil.copy2(str(src), str(dst))
                        logger.info("Extracted %s to %s", name, dst)

            # Copy filesystem squashfs for HTTP serving
            squashfs = casper / "ubuntu-server-minimal.squashfs"
            if squashfs.exists():
                shutil.copy2(str(squashfs), str(http_dir / squashfs.name))
                logger.info("Copied squashfs to HTTP directory")

        finally:
            # Unmount
            if sys.platform == "darwin":
                subprocess.run(
                    ["hdiutil", "detach", str(mount_point)],
                    capture_output=True,
                )
            else:
                subprocess.run(
                    ["umount", str(mount_point)],
                    capture_output=True,
                )

    logger.info("PXE files extracted successfully")
    return True


def _sha256sum(path: Path) -> str:
    """Calculate SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Prepare NetBoot installer files"
    )
    parser.add_argument("--iso-url", default=DEFAULT_ISO_URL, help="Ubuntu ISO URL")
    parser.add_argument("--iso-sha256", default="", help="Expected SHA-256 hash")
    parser.add_argument("--iso-dir", default="netboot/iso", help="ISO storage dir")
    parser.add_argument("--tftp-dir", default="netboot/tftp", help="TFTP root dir")
    parser.add_argument("--http-dir", default="netboot/http", help="HTTP root dir")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    iso_path = Path(args.iso_dir) / "ubuntu-24.04-server.iso"

    if not download_iso(args.iso_url, iso_path, args.iso_sha256):
        sys.exit(1)

    if not extract_pxe_files(
        iso_path, Path(args.tftp_dir), Path(args.http_dir)
    ):
        sys.exit(1)

    logger.info("Installer preparation complete")


if __name__ == "__main__":
    main()
