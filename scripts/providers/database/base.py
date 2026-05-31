"""Abstract base class for Viceroy workspace repositories.

The workspace repository tracks metadata about every workspace: its current
tier, status, access history, and policy transitions. Business logic code
interacts only with this ABC — never with a concrete database implementation.

To implement a new database provider:

1. Create a new module in ``providers/database/``.
2. Subclass ``WorkspaceRepository`` and implement all abstract methods.
3. Decorate the class with ``@database_provider("your-name")``.
4. Import the module in ``providers/database/__init__.py``.

The provider will then be available via ``get_database_provider("your-name")``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from models import Workspace, WorkspaceAccess


class WorkspaceRepository(ABC):
    """Abstract interface for workspace metadata storage."""

    @abstractmethod
    def initialize(self) -> None:
        """Create the database schema if it does not exist.

        Must be idempotent: calling this on an already-initialized database
        must be a no-op.
        """

    @abstractmethod
    def register(self, workspace: Workspace) -> None:
        """Insert a new workspace record.

        Args:
            workspace: The workspace to register.

        Raises:
            ValueError: If a workspace with the same ``task_id`` already exists.
        """

    @abstractmethod
    def get(self, task_id: str) -> Optional[Workspace]:
        """Retrieve a workspace by task ID.

        Args:
            task_id: Unique workspace identifier.

        Returns:
            The workspace record, or ``None`` if not found.
        """

    @abstractmethod
    def update(self, task_id: str, **fields: Any) -> None:
        """Update specific fields on a workspace record.

        Args:
            task_id: Unique workspace identifier.
            **fields: Column names and new values.

        Raises:
            KeyError: If the workspace does not exist.
        """

    @abstractmethod
    def delete(self, task_id: str) -> None:
        """Delete a workspace record.

        Args:
            task_id: Unique workspace identifier.

        Raises:
            KeyError: If the workspace does not exist.
        """

    @abstractmethod
    def query(self, **filters: Any) -> list[Workspace]:
        """Query workspaces matching the given filters.

        Supported filter keys: ``status``, ``tier``, ``pinned``,
        ``conversation_status``.

        Args:
            **filters: Field names and expected values.

        Returns:
            A list of matching workspace records.
        """

    @abstractmethod
    def record_access(self, access: WorkspaceAccess) -> None:
        """Record an access log entry for a workspace.

        Args:
            access: The access log entry.
        """

    @abstractmethod
    def get_access_history(
        self,
        task_id: str,
        limit: int = 50,
    ) -> list[WorkspaceAccess]:
        """Retrieve access history for a workspace, newest first.

        Args:
            task_id: Unique workspace identifier.
            limit: Maximum number of entries to return.

        Returns:
            A list of access log entries, ordered newest first.
        """

    def health_check(self) -> tuple[bool, str]:
        """Verify the database connection is healthy.

        Returns:
            A tuple of ``(healthy, message)``. Default implementation
            returns ``(True, "ok")``.
        """
        return True, "ok"
