"""Unit tests for scripts/providers/database/postgresql.py."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent / "scripts"))

from providers.registry import get_database_provider


class TestPostgreSQLRegistration:
    def test_postgresql_provider_registered(self):
        PGClass = get_database_provider("postgresql")
        assert PGClass is not None
        assert PGClass.__name__ == "PostgreSQLRepository"

    def test_serial_type_returns_serial(self):
        from providers.database.postgresql import PostgreSQLRepository

        # Create instance without connecting (mock psycopg2 import)
        repo = PostgreSQLRepository.__new__(PostgreSQLRepository)
        assert repo._serial_type() == "SERIAL"

    def test_placeholder_returns_percent_s(self):
        from providers.database.postgresql import PostgreSQLRepository

        repo = PostgreSQLRepository.__new__(PostgreSQLRepository)
        assert repo._placeholder() == "%s"
