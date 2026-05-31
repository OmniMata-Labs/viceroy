"""Unit tests for scripts/workspace_janitor.py."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from models import Policy, Workspace, WorkspaceStatus, ConversationStatus
from workspace_janitor import StorageJanitor


def _make_match_context(
    task_id: str = "task-1",
    status: WorkspaceStatus = WorkspaceStatus.running,
    tier: str = "primary",
    pinned: bool = False,
    conversation_status: ConversationStatus = ConversationStatus.unknown,
    age_hours: float = 48.0,
    idle_hours: float = 48.0,
    size_bytes: int = 1024,
) -> SimpleNamespace:
    """Create a mock PolicyMatch context matching what _policy_matches expects."""
    return SimpleNamespace(
        task_id=task_id,
        status=status,
        tier=tier,
        pinned=pinned,
        conversation_status=conversation_status,
        age_hours=age_hours,
        idle_hours=idle_hours,
        size_bytes=size_bytes,
    )


def _make_workspace(
    task_id: str = "task-1",
    status: WorkspaceStatus = WorkspaceStatus.running,
    tier: str = "primary",
    pinned: bool = False,
    output_size_bytes: int = 1024,
    age_hours: float = 48,
) -> Workspace:
    """Create a Workspace with controllable age."""
    now = datetime.utcnow()
    created = now - timedelta(hours=age_hours)
    return Workspace(
        task_id=task_id,
        status=status,
        tier=tier,
        created_at=created,
        updated_at=created,
        pinned=pinned,
        output_size_bytes=output_size_bytes,
    )


def _make_config(
    workspaces: list[Workspace] | None = None,
    policies: list[Policy] | None = None,
    tiers: dict | None = None,
) -> SimpleNamespace:
    """Create a mock RuntimeConfig."""
    mock_repo = MagicMock()
    mock_repo.query.return_value = workspaces or []

    if tiers is None:
        tiers = {
            "primary": MagicMock(),
            "nearline": MagicMock(),
            "discarded": MagicMock(),
        }

    return SimpleNamespace(
        tiers=tiers,
        tier_meta={},
        tier_order=["primary", "nearline", "discarded"],
        policies=policies or [],
        repository=mock_repo,
        pressure_rules=[],
        raw={"agent": {"workspaces": {"trash_grace_period_hours": 168}}},
    )


class TestPinnedWorkspace:
    def test_pinned_workspace_skips_all_policies(self):
        pinned_ws = _make_workspace(pinned=True)
        policy = Policy(
            name="move-all",
            match={},
            action="transition",
            to_tier="nearline",
        )
        config = _make_config(workspaces=[pinned_ws], policies=[policy])

        janitor = StorageJanitor(config, dry_run=False)
        metrics = janitor.run()

        assert metrics["workspaces_evaluated"] == 1
        assert metrics["transitions"] == 0


class TestPolicyMatching:
    def test_first_matching_policy_wins(self):
        ws = _make_workspace(status=WorkspaceStatus.complete, age_hours=100)

        policy1 = Policy(
            name="first-match",
            match={"status": "complete"},
            action="transition",
            to_tier="nearline",
        )
        policy2 = Policy(
            name="second-match",
            match={"status": "complete"},
            action="transition",
            to_tier="discarded",
        )

        tiers = {
            "primary": MagicMock(),
            "nearline": MagicMock(),
            "discarded": MagicMock(),
        }
        tiers["primary"].retrieve.return_value = True

        config = _make_config(
            workspaces=[ws],
            policies=[policy1, policy2],
            tiers=tiers,
        )

        janitor = StorageJanitor(config, dry_run=False)
        ctx = _make_match_context(
            task_id=ws.task_id, status=ws.status, tier=ws.tier,
        )
        janitor._build_match_context = MagicMock(return_value=ctx)
        janitor.run()

        # Only nearline (first policy) should have store called
        tiers["nearline"].store.assert_called_once()
        tiers["discarded"].store.assert_not_called()

    def test_no_matching_policy_retains_workspace(self):
        ws = _make_workspace(status=WorkspaceStatus.running)

        policy = Policy(
            name="only-errors",
            match={"status": "error"},
            action="transition",
            to_tier="discarded",
        )

        config = _make_config(workspaces=[ws], policies=[policy])
        janitor = StorageJanitor(config, dry_run=False)
        ctx = _make_match_context(
            task_id=ws.task_id, status=ws.status, tier=ws.tier,
        )
        janitor._build_match_context = MagicMock(return_value=ctx)
        metrics = janitor.run()

        assert metrics["transitions"] == 0


class TestDryRun:
    def test_dry_run_makes_no_changes(self):
        ws = _make_workspace(status=WorkspaceStatus.complete)

        policy = Policy(
            name="move-complete",
            match={"status": "complete"},
            action="transition",
            to_tier="nearline",
        )

        tiers = {
            "primary": MagicMock(),
            "nearline": MagicMock(),
            "discarded": MagicMock(),
        }
        config = _make_config(workspaces=[ws], policies=[policy], tiers=tiers)

        janitor = StorageJanitor(config, dry_run=True)
        ctx = _make_match_context(
            task_id=ws.task_id, status=ws.status, tier=ws.tier,
        )
        janitor._build_match_context = MagicMock(return_value=ctx)
        metrics = janitor.run()

        # No actual storage operations should have been called
        tiers["primary"].retrieve.assert_not_called()
        tiers["nearline"].store.assert_not_called()
        config.repository.update.assert_not_called()

    def test_dry_run_still_evaluates(self):
        ws = _make_workspace(status=WorkspaceStatus.complete)

        policy = Policy(
            name="move-complete",
            match={"status": "complete"},
            action="transition",
            to_tier="nearline",
        )

        config = _make_config(workspaces=[ws], policies=[policy])
        janitor = StorageJanitor(config, dry_run=True)
        ctx = _make_match_context(
            task_id=ws.task_id, status=ws.status, tier=ws.tier,
        )
        janitor._build_match_context = MagicMock(return_value=ctx)
        metrics = janitor.run()

        assert metrics["workspaces_evaluated"] == 1


class TestTransition:
    def test_transition_stores_before_deleting_source(self):
        ws = _make_workspace(status=WorkspaceStatus.complete)
        policy = Policy(
            name="archive", match={"status": "complete"},
            action="transition", to_tier="nearline",
        )

        call_order = []
        tiers = {
            "primary": MagicMock(),
            "nearline": MagicMock(),
            "discarded": MagicMock(),
        }
        tiers["primary"].retrieve.side_effect = lambda *a, **kw: (call_order.append("retrieve"), True)[1]
        tiers["nearline"].store.side_effect = lambda *a, **kw: call_order.append("store")
        tiers["primary"].delete.side_effect = lambda *a, **kw: call_order.append("delete")

        config = _make_config(workspaces=[ws], policies=[policy], tiers=tiers)
        janitor = StorageJanitor(config, dry_run=False)
        ctx = _make_match_context(
            task_id=ws.task_id, status=ws.status, tier=ws.tier,
        )
        janitor._build_match_context = MagicMock(return_value=ctx)
        janitor.run()

        assert call_order == ["retrieve", "store", "delete"]
