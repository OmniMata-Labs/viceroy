"""Shared SQL implementation for Viceroy workspace repositories.

Provides the common DDL, CRUD, and query logic used by both SQLite and
PostgreSQL. Subclasses supply the database connection and dialect-specific
details.
"""

from __future__ import annotations

import json
import logging
from abc import abstractmethod
from datetime import datetime
from typing import Any, Optional

from models import (
    ConversationStatus,
    Workspace,
    WorkspaceAccess,
    WorkspaceStatus,
)
from providers.database.base import WorkspaceRepository

logger = logging.getLogger(__name__)


class SQLRepository(WorkspaceRepository):
    """Base SQL implementation for workspace metadata storage.

    Subclasses must implement ``_get_connection()``, ``_serial_type()``,
    and ``_placeholder()``.
    """

    @abstractmethod
    def _get_connection(self) -> Any:
        """Return an active database connection."""

    @abstractmethod
    def _serial_type(self) -> str:
        """Return the SQL type for auto-increment primary keys."""

    def _placeholder(self) -> str:
        """Return the parameter placeholder for this SQL dialect.

        Returns ``?`` for SQLite, ``%s`` for PostgreSQL.
        """
        return "?"

    def initialize(self) -> None:
        """Create tables if they do not exist (idempotent)."""
        ph = self._placeholder()
        serial = self._serial_type()
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS workspaces (
                id {serial} PRIMARY KEY,
                task_id TEXT UNIQUE NOT NULL,
                status TEXT NOT NULL DEFAULT 'running',
                tier TEXT NOT NULL DEFAULT 'primary',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                conversation_id TEXT,
                conversation_status TEXT DEFAULT 'unknown',
                pinned INTEGER DEFAULT 0,
                output_size_bytes INTEGER DEFAULT 0,
                location_key TEXT,
                sandbox_id TEXT,
                policy_history TEXT DEFAULT '[]',
                metadata TEXT DEFAULT '{{}}',
                last_accessed_at TEXT
            )
        """)

        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS workspace_access (
                id {serial} PRIMARY KEY,
                task_id TEXT NOT NULL,
                accessed_at TEXT NOT NULL,
                access_type TEXT NOT NULL,
                details TEXT
            )
        """)

        # Create indexes if they don't exist
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_workspaces_status ON workspaces(status)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_workspaces_tier ON workspaces(tier)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_workspace_access_task_id "
            "ON workspace_access(task_id)"
        )

        conn.commit()
        logger.info("Database schema initialized")

    def _row_to_workspace(self, row: Any) -> Workspace:
        """Deserialize a database row to a Workspace dataclass."""
        if isinstance(row, dict):
            data = row
        else:
            # Assume tuple/sequence with known column order
            columns = [
                "id", "task_id", "status", "tier", "created_at", "updated_at",
                "conversation_id", "conversation_status", "pinned",
                "output_size_bytes", "location_key", "sandbox_id",
                "policy_history", "metadata", "last_accessed_at",
            ]
            data = dict(zip(columns, row))

        return Workspace(
            task_id=data["task_id"],
            status=WorkspaceStatus(data["status"]),
            tier=data["tier"],
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            conversation_id=data.get("conversation_id"),
            conversation_status=ConversationStatus(
                data.get("conversation_status", "unknown")
            ),
            pinned=bool(data.get("pinned", 0)),
            output_size_bytes=data.get("output_size_bytes", 0),
            location_key=data.get("location_key"),
            sandbox_id=data.get("sandbox_id"),
            policy_history=json.loads(data.get("policy_history", "[]")),
            metadata=json.loads(data.get("metadata", "{}")),
            last_accessed_at=(
                datetime.fromisoformat(data["last_accessed_at"])
                if data.get("last_accessed_at")
                else None
            ),
        )

    def _row_to_access(self, row: Any) -> WorkspaceAccess:
        """Deserialize a database row to a WorkspaceAccess dataclass."""
        if isinstance(row, dict):
            data = row
        else:
            columns = ["id", "task_id", "accessed_at", "access_type", "details"]
            data = dict(zip(columns, row))

        return WorkspaceAccess(
            task_id=data["task_id"],
            accessed_at=datetime.fromisoformat(data["accessed_at"]),
            access_type=data["access_type"],
            details=data.get("details"),
        )

    def register(self, workspace: Workspace) -> None:
        """Insert a new workspace record."""
        ph = self._placeholder()
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(
                f"""INSERT INTO workspaces
                    (task_id, status, tier, created_at, updated_at,
                     conversation_id, conversation_status, pinned,
                     output_size_bytes, location_key, sandbox_id,
                     policy_history, metadata, last_accessed_at)
                    VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph},
                            {ph}, {ph}, {ph}, {ph}, {ph}, {ph})""",
                (
                    workspace.task_id,
                    workspace.status.value,
                    workspace.tier,
                    workspace.created_at.isoformat(),
                    workspace.updated_at.isoformat(),
                    workspace.conversation_id,
                    workspace.conversation_status.value,
                    int(workspace.pinned),
                    workspace.output_size_bytes,
                    workspace.location_key,
                    workspace.sandbox_id,
                    json.dumps(workspace.policy_history),
                    json.dumps(workspace.metadata),
                    workspace.last_accessed_at.isoformat()
                    if workspace.last_accessed_at
                    else None,
                ),
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if "UNIQUE" in str(exc).upper() or "unique" in str(exc).lower():
                raise ValueError(
                    f"Workspace {workspace.task_id!r} already exists"
                ) from exc
            raise

    def get(self, task_id: str) -> Optional[Workspace]:
        """Retrieve a workspace by task ID."""
        ph = self._placeholder()
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            f"SELECT * FROM workspaces WHERE task_id = {ph}", (task_id,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return self._row_to_workspace(row)

    def update(self, task_id: str, **fields: Any) -> None:
        """Update specific fields on a workspace record."""
        if not fields:
            return

        ph = self._placeholder()
        conn = self._get_connection()

        # Check existence
        existing = self.get(task_id)
        if existing is None:
            raise KeyError(f"Workspace {task_id!r} not found")

        # Serialize special fields
        serialized_fields: dict[str, Any] = {}
        for key, value in fields.items():
            if key == "policy_history" and isinstance(value, list):
                serialized_fields[key] = json.dumps(value)
            elif key == "metadata" and isinstance(value, dict):
                serialized_fields[key] = json.dumps(value)
            elif key == "pinned" and isinstance(value, bool):
                serialized_fields[key] = int(value)
            elif key == "status" and isinstance(value, WorkspaceStatus):
                serialized_fields[key] = value.value
            elif key == "conversation_status" and isinstance(value, ConversationStatus):
                serialized_fields[key] = value.value
            elif isinstance(value, datetime):
                serialized_fields[key] = value.isoformat()
            else:
                serialized_fields[key] = value

        # Always update updated_at
        serialized_fields["updated_at"] = datetime.utcnow().isoformat()

        set_clause = ", ".join(f"{k} = {ph}" for k in serialized_fields)
        values = list(serialized_fields.values()) + [task_id]

        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE workspaces SET {set_clause} WHERE task_id = {ph}",
            values,
        )
        conn.commit()

    def delete(self, task_id: str) -> None:
        """Delete a workspace record."""
        ph = self._placeholder()
        conn = self._get_connection()

        existing = self.get(task_id)
        if existing is None:
            raise KeyError(f"Workspace {task_id!r} not found")

        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM workspaces WHERE task_id = {ph}", (task_id,))
        cursor.execute(
            f"DELETE FROM workspace_access WHERE task_id = {ph}", (task_id,)
        )
        conn.commit()

    def query(self, **filters: Any) -> list[Workspace]:
        """Query workspaces matching the given filters."""
        ph = self._placeholder()
        conn = self._get_connection()

        conditions: list[str] = []
        values: list[Any] = []

        for key, value in filters.items():
            if key == "pinned" and isinstance(value, bool):
                conditions.append(f"pinned = {ph}")
                values.append(int(value))
            elif key == "status" and isinstance(value, WorkspaceStatus):
                conditions.append(f"status = {ph}")
                values.append(value.value)
            elif key == "conversation_status" and isinstance(value, ConversationStatus):
                conditions.append(f"conversation_status = {ph}")
                values.append(value.value)
            else:
                conditions.append(f"{key} = {ph}")
                values.append(value)

        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)

        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM workspaces {where}", values)
        rows = cursor.fetchall()
        return [self._row_to_workspace(row) for row in rows]

    def record_access(self, access: WorkspaceAccess) -> None:
        """Record an access log entry."""
        ph = self._placeholder()
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            f"""INSERT INTO workspace_access
                (task_id, accessed_at, access_type, details)
                VALUES ({ph}, {ph}, {ph}, {ph})""",
            (
                access.task_id,
                access.accessed_at.isoformat(),
                access.access_type,
                access.details,
            ),
        )
        conn.commit()

    def get_access_history(
        self,
        task_id: str,
        limit: int = 50,
    ) -> list[WorkspaceAccess]:
        """Retrieve access history for a workspace, newest first."""
        ph = self._placeholder()
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            f"""SELECT * FROM workspace_access
                WHERE task_id = {ph}
                ORDER BY accessed_at DESC
                LIMIT {ph}""",
            (task_id, limit),
        )
        rows = cursor.fetchall()
        return [self._row_to_access(row) for row in rows]
