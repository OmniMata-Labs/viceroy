"""SQLite workspace repository for Viceroy.

Single-file database suitable for personal and small deployments.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from providers.database.sql_base import SQLRepository
from providers.registry import database_provider

logger = logging.getLogger(__name__)


@database_provider("sqlite")
class SQLiteRepository(SQLRepository):
    """Workspace repository backed by SQLite.

    Configuration keys:
        path (str): Path to the SQLite database file.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self._db_path = Path(config["path"])
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None

    def _get_connection(self) -> Any:
        """Return a lazy SQLite connection with Row factory."""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self._db_path))
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _serial_type(self) -> str:
        """Return SQLite auto-increment type."""
        return "INTEGER"

    def _placeholder(self) -> str:
        """Return SQLite parameter placeholder."""
        return "?"

    def health_check(self) -> tuple[bool, str]:
        """Verify the SQLite database is accessible."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            return True, "ok"
        except sqlite3.Error as exc:
            return False, f"SQLite error: {exc}"
