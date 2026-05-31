"""Unit tests for scripts/providers/database/sqlite.py and sql_base.py."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent / "scripts"))

from models import Workspace, WorkspaceAccess, WorkspaceStatus, ConversationStatus
from providers.database.sqlite import SQLiteRepository


@pytest.fixture
def sqlite_repo(tmp_path: Path) -> SQLiteRepository:
    """Create a SQLiteRepository with a temp database file."""
    db_path = tmp_path / "test.db"
    repo = SQLiteRepository({"path": str(db_path)})
    repo.initialize()
    return repo


@pytest.fixture
def sample_workspace() -> Workspace:
    """Create a sample Workspace for testing."""
    now = datetime.utcnow()
    return Workspace(
        task_id="task-100",
        status=WorkspaceStatus.running,
        tier="primary",
        created_at=now,
        updated_at=now,
        conversation_id="conv-abc",
        conversation_status=ConversationStatus.active,
        pinned=False,
        output_size_bytes=1024,
    )


class TestInitialize:
    def test_initialize_creates_tables(self, tmp_path: Path):
        db_path = tmp_path / "fresh.db"
        repo = SQLiteRepository({"path": str(db_path)})
        repo.initialize()

        conn = repo._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row["name"] for row in cursor.fetchall()]
        assert "workspaces" in tables
        assert "workspace_access" in tables

    def test_initialize_is_idempotent(self, tmp_path: Path):
        db_path = tmp_path / "idem.db"
        repo = SQLiteRepository({"path": str(db_path)})
        repo.initialize()
        # Second call should not raise
        repo.initialize()

        conn = repo._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT count(*) as cnt FROM workspaces")
        assert cursor.fetchone()["cnt"] == 0


class TestRegisterAndGet:
    def test_register_and_get_workspace(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)
        retrieved = sqlite_repo.get(sample_workspace.task_id)

        assert retrieved is not None
        assert retrieved.task_id == sample_workspace.task_id
        assert retrieved.status == WorkspaceStatus.running
        assert retrieved.tier == "primary"
        assert retrieved.conversation_id == "conv-abc"
        assert retrieved.output_size_bytes == 1024
        assert retrieved.pinned is False

    def test_get_nonexistent_returns_none(self, sqlite_repo: SQLiteRepository):
        result = sqlite_repo.get("nonexistent-task")
        assert result is None

    def test_register_duplicate_raises_value_error(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)
        with pytest.raises(ValueError, match="already exists"):
            sqlite_repo.register(sample_workspace)


class TestUpdate:
    def test_update_workspace_fields(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)
        sqlite_repo.update(
            sample_workspace.task_id,
            tier="nearline",
            pinned=True,
            output_size_bytes=2048,
        )

        ws = sqlite_repo.get(sample_workspace.task_id)
        assert ws.tier == "nearline"
        assert ws.pinned is True
        assert ws.output_size_bytes == 2048

    def test_update_nonexistent_raises_key_error(
        self, sqlite_repo: SQLiteRepository
    ):
        with pytest.raises(KeyError, match="not found"):
            sqlite_repo.update("nonexistent", tier="primary")

    def test_update_status_enum(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)
        sqlite_repo.update(
            sample_workspace.task_id,
            status=WorkspaceStatus.complete,
        )
        ws = sqlite_repo.get(sample_workspace.task_id)
        assert ws.status == WorkspaceStatus.complete


class TestDelete:
    def test_delete_workspace(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)
        sqlite_repo.delete(sample_workspace.task_id)
        assert sqlite_repo.get(sample_workspace.task_id) is None

    def test_delete_nonexistent_raises_key_error(
        self, sqlite_repo: SQLiteRepository
    ):
        with pytest.raises(KeyError, match="not found"):
            sqlite_repo.delete("nonexistent")


class TestQuery:
    def test_query_all(self, sqlite_repo: SQLiteRepository):
        now = datetime.utcnow()
        for i in range(3):
            ws = Workspace(
                task_id=f"task-{i}",
                status=WorkspaceStatus.running,
                tier="primary",
                created_at=now,
                updated_at=now,
            )
            sqlite_repo.register(ws)

        results = sqlite_repo.query()
        assert len(results) == 3

    def test_query_filters_by_status(self, sqlite_repo: SQLiteRepository):
        now = datetime.utcnow()
        sqlite_repo.register(Workspace(
            task_id="running-1",
            status=WorkspaceStatus.running,
            tier="primary",
            created_at=now,
            updated_at=now,
        ))
        sqlite_repo.register(Workspace(
            task_id="complete-1",
            status=WorkspaceStatus.complete,
            tier="primary",
            created_at=now,
            updated_at=now,
        ))
        sqlite_repo.register(Workspace(
            task_id="error-1",
            status=WorkspaceStatus.error,
            tier="primary",
            created_at=now,
            updated_at=now,
        ))

        running = sqlite_repo.query(status=WorkspaceStatus.running)
        assert len(running) == 1
        assert running[0].task_id == "running-1"

        complete = sqlite_repo.query(status=WorkspaceStatus.complete)
        assert len(complete) == 1
        assert complete[0].task_id == "complete-1"

    def test_query_filters_by_tier(self, sqlite_repo: SQLiteRepository):
        now = datetime.utcnow()
        sqlite_repo.register(Workspace(
            task_id="t1", status=WorkspaceStatus.running,
            tier="primary", created_at=now, updated_at=now,
        ))
        sqlite_repo.register(Workspace(
            task_id="t2", status=WorkspaceStatus.running,
            tier="nearline", created_at=now, updated_at=now,
        ))

        results = sqlite_repo.query(tier="nearline")
        assert len(results) == 1
        assert results[0].task_id == "t2"


class TestAccessHistory:
    def test_record_and_get_access_history(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)

        now = datetime.utcnow()
        sqlite_repo.record_access(WorkspaceAccess(
            task_id=sample_workspace.task_id,
            accessed_at=now,
            access_type="read",
            details="via API",
        ))
        sqlite_repo.record_access(WorkspaceAccess(
            task_id=sample_workspace.task_id,
            accessed_at=now,
            access_type="download",
            details="output.txt",
        ))

        history = sqlite_repo.get_access_history(sample_workspace.task_id)
        assert len(history) == 2
        assert history[0].access_type in ("read", "download")

    def test_access_history_respects_limit(
        self, sqlite_repo: SQLiteRepository, sample_workspace: Workspace
    ):
        sqlite_repo.register(sample_workspace)

        now = datetime.utcnow()
        for i in range(10):
            sqlite_repo.record_access(WorkspaceAccess(
                task_id=sample_workspace.task_id,
                accessed_at=now,
                access_type="read",
            ))

        history = sqlite_repo.get_access_history(sample_workspace.task_id, limit=3)
        assert len(history) == 3


class TestHealthCheck:
    def test_health_check_ok(self, sqlite_repo: SQLiteRepository):
        healthy, msg = sqlite_repo.health_check()
        assert healthy is True
        assert msg == "ok"
