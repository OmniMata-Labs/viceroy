"""Unit tests for scripts/workspace_manager.py."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from models import Workspace, WorkspaceStatus


@pytest.fixture(autouse=True)
def _set_api_token(monkeypatch):
    """Set the API token env var for all tests."""
    monkeypatch.setenv("WORKSPACE_API_TOKEN", "test-token-123")


@pytest.fixture
def mock_runtime():
    """Create a mock RuntimeConfig for the workspace manager."""
    mock_repo = MagicMock()
    runtime = SimpleNamespace(
        tiers={"primary": MagicMock(), "nearline": MagicMock()},
        tier_meta={},
        tier_order=["primary", "nearline"],
        policies=[],
        repository=mock_repo,
        pressure_rules=[],
        versions={},
        raw={},
    )
    return runtime


@pytest.fixture
def client(mock_runtime):
    """Create a FastAPI TestClient with mocked runtime."""
    import workspace_manager

    workspace_manager._runtime = mock_runtime

    client = TestClient(workspace_manager.app)
    yield client

    # Clean up global state
    workspace_manager._runtime = None


def _auth_headers() -> dict:
    return {"Authorization": "Bearer test-token-123"}


class TestHealthEndpoint:
    def test_health_endpoint_returns_ok(self, client, mock_runtime):
        mock_runtime.repository.health_check.return_value = (True, "ok")
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_health_endpoint_unhealthy(self, client, mock_runtime):
        mock_runtime.repository.health_check.return_value = (False, "db down")
        response = client.get("/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"


class TestAuthentication:
    def test_list_workspaces_requires_auth(self, client):
        response = client.get("/workspaces")
        assert response.status_code in (401, 403)

    def test_list_workspaces_rejects_invalid_token(self, client):
        response = client.get(
            "/workspaces",
            headers={"Authorization": "Bearer wrong-token"},
        )
        assert response.status_code == 401

    def test_list_workspaces_with_valid_token(self, client, mock_runtime):
        mock_runtime.repository.query.return_value = []
        response = client.get("/workspaces", headers=_auth_headers())
        assert response.status_code == 200
        assert response.json() == []


class TestWorkspaceEndpoints:
    def test_list_workspaces_returns_data(self, client, mock_runtime):
        now = datetime.utcnow()
        ws = Workspace(
            task_id="task-1",
            status=WorkspaceStatus.running,
            tier="primary",
            created_at=now,
            updated_at=now,
        )
        mock_runtime.repository.query.return_value = [ws]

        response = client.get("/workspaces", headers=_auth_headers())
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["task_id"] == "task-1"

    def test_get_workspace_not_found(self, client, mock_runtime):
        mock_runtime.repository.get.return_value = None
        response = client.get(
            "/workspaces/nonexistent", headers=_auth_headers()
        )
        assert response.status_code == 404

    def test_get_workspace_detail(self, client, mock_runtime):
        now = datetime.utcnow()
        ws = Workspace(
            task_id="task-2",
            status=WorkspaceStatus.complete,
            tier="primary",
            created_at=now,
            updated_at=now,
        )
        mock_runtime.repository.get.return_value = ws

        response = client.get(
            "/workspaces/task-2", headers=_auth_headers()
        )
        assert response.status_code == 200
        assert response.json()["task_id"] == "task-2"

    def test_delete_pinned_workspace_fails(self, client, mock_runtime):
        now = datetime.utcnow()
        ws = Workspace(
            task_id="pinned-1",
            status=WorkspaceStatus.running,
            tier="primary",
            created_at=now,
            updated_at=now,
            pinned=True,
        )
        mock_runtime.repository.get.return_value = ws

        response = client.delete(
            "/workspaces/pinned-1", headers=_auth_headers()
        )
        assert response.status_code == 409
