"""Abstract base class for Viceroy storage providers.

Storage providers manage the persistence of workspace output files across
different storage tiers (local filesystem, S3-compatible object stores, etc.).

To implement a new storage provider:

1. Create a new module in ``providers/storage/``.
2. Subclass ``StorageProvider`` and implement all abstract methods.
3. Decorate the class with ``@storage_provider("your-name")``.
4. Import the module in ``providers/storage/__init__.py``.

The provider will then be available via ``get_storage_provider("your-name")``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional


class StorageProvider(ABC):
    """Abstract interface for workspace storage backends.

    All methods that accept ``location_key`` use it as an opaque identifier
    for where the workspace data lives within the provider. When ``None``,
    the provider uses the ``task_id`` as the default key.
    """

    @abstractmethod
    def store(self, task_id: str, source_path: Path) -> str:
        """Store workspace output files.

        Args:
            task_id: Unique workspace identifier.
            source_path: Local directory containing files to store.

        Returns:
            A location key that can be used to retrieve the data later.
        """

    @abstractmethod
    def retrieve(
        self,
        task_id: str,
        destination: Path,
        location_key: Optional[str] = None,
    ) -> bool:
        """Retrieve workspace files to a local directory.

        Args:
            task_id: Unique workspace identifier.
            destination: Local directory to write files into.
            location_key: Provider-specific location. Defaults to task_id.

        Returns:
            ``True`` if files were retrieved successfully, ``False`` if the
            workspace does not exist in this provider.
        """

    @abstractmethod
    def delete(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> bool:
        """Delete all stored files for a workspace.

        Args:
            task_id: Unique workspace identifier.
            location_key: Provider-specific location. Defaults to task_id.

        Returns:
            ``True`` if files were deleted, ``False`` if not found.
        """

    @abstractmethod
    def exists(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> bool:
        """Check whether workspace data exists in this provider.

        Args:
            task_id: Unique workspace identifier.
            location_key: Provider-specific location. Defaults to task_id.

        Returns:
            ``True`` if the workspace data exists.
        """

    @abstractmethod
    def get_size_bytes(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> int:
        """Return the total size in bytes of stored workspace data.

        Args:
            task_id: Unique workspace identifier.
            location_key: Provider-specific location. Defaults to task_id.

        Returns:
            Size in bytes. Returns ``0`` if the workspace does not exist.
        """

    @abstractmethod
    def list_workspaces(self) -> list[str]:
        """List all workspace task IDs stored in this provider.

        Returns:
            A list of task_id strings.
        """

    def health_check(self) -> tuple[bool, str]:
        """Verify the provider is operational.

        Returns:
            A tuple of ``(healthy, message)``. Default implementation
            returns ``(True, "ok")``.
        """
        return True, "ok"
