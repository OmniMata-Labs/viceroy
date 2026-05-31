"""Local filesystem storage provider for Viceroy workspaces.

Stores workspace outputs as directories or compressed tar.gz archives
on the local filesystem.
"""

from __future__ import annotations

import logging
import shutil
import tarfile
import tempfile
from pathlib import Path
from typing import Any, Optional

from providers.registry import storage_provider
from providers.storage.base import StorageProvider

logger = logging.getLogger(__name__)


@storage_provider("local")
class LocalStorageProvider(StorageProvider):
    """Storage provider backed by the local filesystem.

    Configuration keys:
        root (str): Base directory for workspace storage.
        compress (bool): If ``True``, store workspaces as ``.tar.gz`` archives.
            Defaults to ``False``.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self.root = Path(config["root"])
        self.compress: bool = config.get("compress", False)
        self.root.mkdir(parents=True, exist_ok=True)

    def _workspace_path(self, task_id: str) -> Path:
        """Return the path for a workspace's stored data."""
        if self.compress:
            return self.root / f"{task_id}.tar.gz"
        return self.root / task_id

    def store(self, task_id: str, source_path: Path) -> str:
        """Store workspace files from *source_path*."""
        dest = self._workspace_path(task_id)
        source_path = Path(source_path)

        if self.compress:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tarfile.open(dest, "w:gz") as tar:
                tar.add(str(source_path), arcname=".")
            logger.info("Stored workspace %s as archive: %s", task_id, dest)
        else:
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(str(source_path), str(dest))
            logger.info("Stored workspace %s at: %s", task_id, dest)

        return str(dest)

    def retrieve(
        self,
        task_id: str,
        destination: Path,
        location_key: Optional[str] = None,
    ) -> bool:
        """Retrieve workspace files to *destination*."""
        source = Path(location_key) if location_key else self._workspace_path(task_id)
        destination = Path(destination)

        if not source.exists():
            logger.warning("Workspace %s not found at %s", task_id, source)
            return False

        destination.mkdir(parents=True, exist_ok=True)

        if source.suffix == ".gz" and source.stem.endswith(".tar"):
            with tarfile.open(source, "r:gz") as tar:
                tar.extractall(str(destination))
        else:
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(str(source), str(destination))

        logger.info("Retrieved workspace %s to %s", task_id, destination)
        return True

    def delete(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> bool:
        """Delete stored workspace data."""
        target = Path(location_key) if location_key else self._workspace_path(task_id)

        if not target.exists():
            logger.warning("Workspace %s not found for deletion at %s", task_id, target)
            return False

        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

        logger.info("Deleted workspace %s at %s", task_id, target)
        return True

    def exists(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> bool:
        """Check if workspace data exists."""
        target = Path(location_key) if location_key else self._workspace_path(task_id)
        return target.exists()

    def get_size_bytes(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> int:
        """Return total size of workspace data in bytes."""
        target = Path(location_key) if location_key else self._workspace_path(task_id)

        if not target.exists():
            return 0

        if target.is_file():
            return target.stat().st_size

        total = 0
        for entry in target.rglob("*"):
            if entry.is_file():
                total += entry.stat().st_size
        return total

    def list_workspaces(self) -> list[str]:
        """List all workspace task IDs in this provider."""
        if not self.root.exists():
            return []

        workspaces: list[str] = []
        for entry in self.root.iterdir():
            name = entry.name
            if name.endswith(".tar.gz"):
                name = name[:-7]  # Strip .tar.gz
            workspaces.append(name)
        return sorted(workspaces)

    def health_check(self) -> tuple[bool, str]:
        """Verify the storage root is writable."""
        try:
            test_file = self.root / ".health_check"
            test_file.write_text("ok")
            test_file.unlink()
            return True, "ok"
        except OSError as exc:
            return False, f"Storage root not writable: {exc}"
