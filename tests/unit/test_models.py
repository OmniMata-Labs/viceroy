"""Unit tests for scripts/models.py."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from models import (
    ConversationStatus,
    Policy,
    PolicyMatch,
    TierConfig,
    Workspace,
    WorkspaceAccess,
    WorkspaceStatus,
)


class TestWorkspaceStatus:
    def test_all_expected_values_exist(self):
        assert WorkspaceStatus.running == "running"
        assert WorkspaceStatus.complete == "complete"
        assert WorkspaceStatus.error == "error"
        assert WorkspaceStatus.orphaned == "orphaned"

    def test_membership(self):
        assert "running" in [s.value for s in WorkspaceStatus]
        assert "complete" in [s.value for s in WorkspaceStatus]
        assert "error" in [s.value for s in WorkspaceStatus]
        assert "orphaned" in [s.value for s in WorkspaceStatus]

    def test_string_enum(self):
        assert isinstance(WorkspaceStatus.running, str)
        assert WorkspaceStatus("running") is WorkspaceStatus.running


class TestConversationStatus:
    def test_all_expected_values_exist(self):
        assert ConversationStatus.active == "active"
        assert ConversationStatus.closed == "closed"
        assert ConversationStatus.deleted == "deleted"
        assert ConversationStatus.unknown == "unknown"

    def test_string_enum(self):
        assert isinstance(ConversationStatus.active, str)
        assert ConversationStatus("closed") is ConversationStatus.closed


class TestWorkspace:
    def test_creation_with_required_fields(self):
        now = datetime.utcnow()
        ws = Workspace(
            task_id="task-123",
            status=WorkspaceStatus.running,
            tier="primary",
            created_at=now,
            updated_at=now,
        )
        assert ws.task_id == "task-123"
        assert ws.status == WorkspaceStatus.running
        assert ws.tier == "primary"
        assert ws.created_at == now
        assert ws.updated_at == now

    def test_default_values(self):
        now = datetime.utcnow()
        ws = Workspace(
            task_id="task-456",
            status=WorkspaceStatus.complete,
            tier="nearline",
            created_at=now,
            updated_at=now,
        )
        assert ws.conversation_id is None
        assert ws.conversation_status == ConversationStatus.unknown
        assert ws.pinned is False
        assert ws.output_size_bytes == 0
        assert ws.location_key is None
        assert ws.sandbox_id is None
        assert ws.policy_history == []
        assert ws.metadata == {}
        assert ws.last_accessed_at is None

    def test_creation_with_all_fields(self):
        now = datetime.utcnow()
        ws = Workspace(
            task_id="task-789",
            status=WorkspaceStatus.error,
            tier="discarded",
            created_at=now,
            updated_at=now,
            conversation_id="conv-abc",
            conversation_status=ConversationStatus.active,
            pinned=True,
            output_size_bytes=1024,
            location_key="/some/path",
            sandbox_id="sandbox-001",
            policy_history=["moved-to-nearline"],
            metadata={"key": "value"},
            last_accessed_at=now,
        )
        assert ws.conversation_id == "conv-abc"
        assert ws.pinned is True
        assert ws.output_size_bytes == 1024
        assert ws.metadata == {"key": "value"}


class TestWorkspaceAccess:
    def test_creation(self):
        now = datetime.utcnow()
        access = WorkspaceAccess(
            task_id="task-123",
            accessed_at=now,
            access_type="read",
        )
        assert access.task_id == "task-123"
        assert access.access_type == "read"
        assert access.details is None

    def test_creation_with_details(self):
        now = datetime.utcnow()
        access = WorkspaceAccess(
            task_id="task-123",
            accessed_at=now,
            access_type="download",
            details="output/result.txt",
        )
        assert access.details == "output/result.txt"


class TestTierConfig:
    def test_creation(self):
        tier = TierConfig(
            name="primary",
            display_name="Local NVMe",
            provider="local",
            config={"root": "/data"},
        )
        assert tier.name == "primary"
        assert tier.provider == "local"
        assert tier.metadata == {}

    def test_creation_with_metadata(self):
        tier = TierConfig(
            name="discarded",
            display_name="Trash",
            provider="local",
            config={"root": "/trash"},
            metadata={"grace_period_days": 30},
        )
        assert tier.metadata["grace_period_days"] == 30


class TestPolicy:
    def test_creation_retain(self):
        policy = Policy(
            name="pinned",
            match={"pinned": True},
            action="retain",
        )
        assert policy.name == "pinned"
        assert policy.action == "retain"
        assert policy.to_tier is None

    def test_creation_transition(self):
        policy = Policy(
            name="cold-move",
            match={"status": "complete"},
            action="transition",
            to_tier="nearline",
        )
        assert policy.to_tier == "nearline"


class TestPolicyMatch:
    def test_creation(self):
        pm = PolicyMatch(
            task_id="task-1",
            status=WorkspaceStatus.running,
            tier="primary",
            pinned=False,
            conversation_status=ConversationStatus.unknown,
            has_conversation_id=False,
            age_days=1.0,
            last_accessed_days=None,
            output_size_bytes=500,
            current_tier="primary",
        )
        assert pm.task_id == "task-1"
        assert pm.age_days == 1.0
        assert pm.current_tier == "primary"
