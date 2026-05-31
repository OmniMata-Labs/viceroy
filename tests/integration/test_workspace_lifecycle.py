"""Integration tests for workspace lifecycle (end-to-end)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))


@pytest.mark.integration
class TestWorkspaceLifecycle:
    def test_full_lifecycle_placeholder(self):
        """Placeholder for full workspace lifecycle integration test.

        Full implementation requires:
        - Running MinIO for S3 storage tiers
        - Running SQLite/PostgreSQL for workspace database
        - Mock or real sandbox provisioning

        Run with: pytest -m integration
        """
        # This test validates the test infrastructure is importable
        from models import Workspace, WorkspaceStatus
        from providers.registry import get_storage_provider, get_database_provider

        assert get_storage_provider("local") is not None
        assert get_database_provider("sqlite") is not None
