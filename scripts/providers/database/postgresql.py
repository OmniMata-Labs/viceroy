"""PostgreSQL workspace repository for Viceroy.

Uses psycopg2 for database connectivity. Suitable for multi-node
deployments with shared state.
"""

from __future__ import annotations

import logging
from typing import Any

from providers.database.sql_base import SQLRepository
from providers.registry import database_provider

logger = logging.getLogger(__name__)


@database_provider("postgresql")
class PostgreSQLRepository(SQLRepository):
    """Workspace repository backed by PostgreSQL.

    Configuration keys:
        host (str): Database hostname.
        port (int): Database port. Defaults to ``5432``.
        database (str): Database name.
        credentials.username (str): Database user.
        credentials.password (str): Database password.
        pool_size (int): Connection pool size. Defaults to ``5``.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        try:
            import psycopg2  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "psycopg2 is required for the PostgreSQL database provider. "
                "Install it with: pip install psycopg2-binary"
            ) from exc

        self._config = config
        self._conn: Any = None

    def _get_connection(self) -> Any:
        """Return a PostgreSQL connection, reconnecting if needed."""
        import psycopg2

        if self._conn is not None:
            try:
                # Check if connection is still alive
                cursor = self._conn.cursor()
                cursor.execute("SELECT 1")
                cursor.close()
                return self._conn
            except (psycopg2.OperationalError, psycopg2.InterfaceError):
                self._conn = None

        credentials = self._config.get("credentials", {})
        self._conn = psycopg2.connect(
            host=self._config.get("host", "localhost"),
            port=self._config.get("port", 5432),
            database=self._config.get("database", "viceroy_workspaces"),
            user=credentials.get("username", "postgres"),
            password=credentials.get("password", ""),
        )
        self._conn.autocommit = False
        return self._conn

    def _serial_type(self) -> str:
        """Return PostgreSQL auto-increment type."""
        return "SERIAL"

    def _placeholder(self) -> str:
        """Return PostgreSQL parameter placeholder."""
        return "%s"

    def health_check(self) -> tuple[bool, str]:
        """Verify the PostgreSQL connection is healthy."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            return True, "ok"
        except Exception as exc:
            return False, f"PostgreSQL error: {exc}"
