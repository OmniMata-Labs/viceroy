"""Integration tests for database providers."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from models import Workspace, WorkspaceAccess, WorkspaceStatus, ConversationStatus
from providers.database.sqlite import SQLiteRepository


@pytest.mark.integration
class TestSQLiteRoundTrip:
    def test_sqlite_round_trip_all_workspace_fields(self, tmp_path: Path):
        """Register a workspace with all fields, retrieve it, and verify."""
        db_path = tmp_path / "integration.db"
        repo = SQLiteRepository({"path": str(db_path)})
        repo.initialize()

        now = datetime.utcnow()
        ws = Workspace(
            task_id="int-task-001",
            status=WorkspaceStatus.running,
            tier="primary",
            created_at=now,
            updated_at=now,
            conversation_id="conv-xyz",
            conversation_status=ConversationStatus.active,
            pinned=True,
            output_size_bytes=4096,
            location_key="/data/int-task-001",
            sandbox_id="sandbox-abc",
            policy_history=["created", "retained"],
            metadata={"source": "test", "priority": 1},
            last_accessed_at=now,
        )

        repo.register(ws)
        retrieved = repo.get("int-task-001")

        assert retrieved is not None
        assert retrieved.task_id == "int-task-001"
        assert retrieved.status == WorkspaceStatus.running
        assert retrieved.tier == "primary"
        assert retrieved.conversation_id == "conv-xyz"
        assert retrieved.conversation_status == ConversationStatus.active
        assert retrieved.pinned is True
        assert retrieved.output_size_bytes == 4096
        assert retrieved.location_key == "/data/int-task-001"
        assert retrieved.sandbox_id == "sandbox-abc"
        assert retrieved.policy_history == ["created", "retained"]
        assert retrieved.metadata == {"source": "test", "priority": 1}
        assert retrieved.last_accessed_at is not None

        # Update and verify
        repo.update("int-task-001", tier="nearline", pinned=False)
        updated = repo.get("int-task-001")
        assert updated.tier == "nearline"
        assert updated.pinned is False

        # Access history
        repo.record_access(WorkspaceAccess(
            task_id="int-task-001",
            accessed_at=now,
            access_type="download",
            details="result.txt",
        ))
        history = repo.get_access_history("int-task-001")
        assert len(history) == 1
        assert history[0].access_type == "download"

        # Delete
        repo.delete("int-task-001")
        assert repo.get("int-task-001") is None
