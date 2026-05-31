#!/usr/bin/env python3
"""Viceroy Workspace Manager — FastAPI REST API for workspace management.

Provides CRUD endpoints for workspace listing, detail, output file access,
pin/unpin, restore from archive, soft delete, health check, and Prometheus
metrics.

Authentication: Bearer token from WORKSPACE_API_TOKEN environment variable.
"""

from __future__ import annotations

import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from models import Workspace, WorkspaceAccess, WorkspaceStatus

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Viceroy Workspace Manager",
    description="Workspace lifecycle management API",
    version="1.0.0",
)

security = HTTPBearer()

# Lazy-loaded runtime config
_runtime: Any = None


def _get_runtime() -> Any:
    """Get or initialize RuntimeConfig."""
    global _runtime
    if _runtime is None:
        sys.path.insert(0, str(Path(__file__).parent))
        from config import load

        config_path = os.environ.get("VICEROY_CONFIG", "config.yml")
        _runtime = load(config_path)
    return _runtime


def _verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    """Verify Bearer token against WORKSPACE_API_TOKEN env var."""
    expected = os.environ.get("WORKSPACE_API_TOKEN", "")
    if not expected:
        raise HTTPException(
            status_code=500,
            detail="WORKSPACE_API_TOKEN not configured",
        )
    if credentials.credentials != expected:
        raise HTTPException(status_code=401, detail="Invalid token")
    return credentials.credentials


# ── Endpoints ────────────────────────────────────────────────────────────────


@app.get("/workspaces")
async def list_workspaces(
    tier: Optional[str] = None,
    status: Optional[str] = None,
    _token: str = Depends(_verify_token),
) -> list[dict[str, Any]]:
    """List all workspaces with optional filtering."""
    runtime = _get_runtime()
    filters: dict[str, Any] = {}
    if tier:
        filters["tier"] = tier
    if status:
        try:
            filters["status"] = WorkspaceStatus(status)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status: {status}. "
                f"Valid values: {[s.value for s in WorkspaceStatus]}",
            )

    workspaces = runtime.repository.query(**filters)
    return [_workspace_to_dict(ws) for ws in workspaces]


@app.get("/workspaces/{task_id}")
async def get_workspace(
    task_id: str,
    _token: str = Depends(_verify_token),
) -> dict[str, Any]:
    """Get workspace detail."""
    runtime = _get_runtime()
    ws = runtime.repository.get(task_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # Record access
    runtime.repository.record_access(
        WorkspaceAccess(
            task_id=task_id,
            accessed_at=datetime.utcnow(),
            access_type="api_view",
        )
    )

    return _workspace_to_dict(ws)


@app.get("/workspaces/{task_id}/outputs")
async def list_outputs(
    task_id: str,
    _token: str = Depends(_verify_token),
) -> list[dict[str, Any]]:
    """List output files for a workspace."""
    runtime = _get_runtime()
    ws = runtime.repository.get(task_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    provider = runtime.tiers.get(ws.tier)
    if provider is None:
        raise HTTPException(
            status_code=500,
            detail=f"Storage tier '{ws.tier}' not configured",
        )

    if not provider.exists(task_id):
        return []

    # List files in the workspace output directory
    # For local provider, we can enumerate files directly
    try:
        size = provider.get_size_bytes(task_id)
    except Exception:
        size = 0

    return [
        {
            "task_id": task_id,
            "tier": ws.tier,
            "total_size_bytes": size,
        }
    ]


@app.get("/workspaces/{task_id}/outputs/{path:path}")
async def download_output(
    task_id: str,
    path: str,
    _token: str = Depends(_verify_token),
) -> FileResponse:
    """Download a specific output file."""
    runtime = _get_runtime()
    ws = runtime.repository.get(task_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    provider = runtime.tiers.get(ws.tier)
    if provider is None:
        raise HTTPException(
            status_code=500,
            detail=f"Storage tier '{ws.tier}' not configured",
        )

    # For local storage, construct the file path
    tier_config = runtime.tier_meta.get(ws.tier, {})
    root = tier_config.get("config", {}).get("root", "/var/lib/viceroy/workspaces")
    file_path = Path(root) / task_id / path

    # Prevent path traversal
    try:
        file_path = file_path.resolve()
        root_path = Path(root).resolve()
        if not str(file_path).startswith(str(root_path)):
            raise HTTPException(status_code=403, detail="Access denied")
    except (ValueError, OSError):
        raise HTTPException(status_code=400, detail="Invalid path")

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    # Record access
    runtime.repository.record_access(
        WorkspaceAccess(
            task_id=task_id,
            accessed_at=datetime.utcnow(),
            access_type="download",
            details=path,
        )
    )

    return FileResponse(file_path)


@app.post("/workspaces/{task_id}/pin")
async def toggle_pin(
    task_id: str,
    _token: str = Depends(_verify_token),
) -> dict[str, Any]:
    """Toggle pin status for a workspace."""
    runtime = _get_runtime()
    ws = runtime.repository.get(task_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    new_pinned = not ws.pinned
    runtime.repository.update(
        task_id,
        pinned=new_pinned,
        updated_at=datetime.utcnow(),
    )

    action = "pinned" if new_pinned else "unpinned"
    logger.info("Workspace %s %s", task_id, action)

    return {"task_id": task_id, "pinned": new_pinned, "action": action}


@app.post("/workspaces/{task_id}/restore")
async def restore_workspace(
    task_id: str,
    _token: str = Depends(_verify_token),
) -> dict[str, Any]:
    """Restore a workspace from archive tier to primary tier."""
    runtime = _get_runtime()
    ws = runtime.repository.get(task_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # Determine primary tier (first in order)
    primary_tier = runtime.tier_order[0] if runtime.tier_order else "primary"

    if ws.tier == primary_tier:
        return {"task_id": task_id, "message": "Already in primary tier"}

    source_provider = runtime.tiers.get(ws.tier)
    target_provider = runtime.tiers.get(primary_tier)

    if source_provider is None or target_provider is None:
        raise HTTPException(
            status_code=500,
            detail="Storage tier not configured",
        )

    import tempfile

    with tempfile.TemporaryDirectory(prefix="viceroy-restore-") as tmpdir:
        tmp_path = Path(tmpdir) / task_id

        if not source_provider.retrieve(task_id, tmp_path):
            raise HTTPException(
                status_code=500,
                detail="Failed to retrieve from archive",
            )

        try:
            target_provider.store(task_id, tmp_path)
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to store in primary tier: {exc}",
            )

        # Delete from source after successful store
        try:
            source_provider.delete(task_id)
        except Exception as exc:
            logger.warning("Failed to delete from source: %s", exc)

    runtime.repository.update(
        task_id,
        tier=primary_tier,
        updated_at=datetime.utcnow(),
    )

    return {
        "task_id": task_id,
        "restored_from": ws.tier,
        "restored_to": primary_tier,
    }


@app.delete("/workspaces/{task_id}")
async def delete_workspace(
    task_id: str,
    _token: str = Depends(_verify_token),
) -> dict[str, Any]:
    """Soft delete a workspace (move to discarded tier)."""
    runtime = _get_runtime()
    ws = runtime.repository.get(task_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    if ws.pinned:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete pinned workspace. Unpin first.",
        )

    runtime.repository.update(
        task_id,
        tier="discarded",
        status=WorkspaceStatus.complete,
        updated_at=datetime.utcnow(),
    )

    logger.info("Workspace %s moved to discarded tier", task_id)

    return {"task_id": task_id, "action": "soft_deleted", "tier": "discarded"}


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    try:
        runtime = _get_runtime()
        healthy, message = runtime.repository.health_check()
        if healthy:
            return {"status": "healthy", "database": message}
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "database": message},
        )
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "error": str(exc)},
        )


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    try:
        runtime = _get_runtime()
        workspaces = runtime.repository.query()

        by_tier: dict[str, int] = {}
        by_status: dict[str, int] = {}
        total_size = 0

        for ws in workspaces:
            by_tier[ws.tier] = by_tier.get(ws.tier, 0) + 1
            by_status[ws.status.value] = by_status.get(ws.status.value, 0) + 1
            total_size += ws.output_size_bytes or 0

        lines = [
            "# HELP viceroy_workspaces_total Total workspaces by tier",
            "# TYPE viceroy_workspaces_total gauge",
        ]
        for tier, count in by_tier.items():
            lines.append(f'viceroy_workspaces_total{{tier="{tier}"}} {count}')

        lines.extend([
            "# HELP viceroy_workspaces_by_status Workspaces by status",
            "# TYPE viceroy_workspaces_by_status gauge",
        ])
        for status, count in by_status.items():
            lines.append(f'viceroy_workspaces_by_status{{status="{status}"}} {count}')

        lines.extend([
            "# HELP viceroy_workspaces_storage_bytes Total storage used",
            "# TYPE viceroy_workspaces_storage_bytes gauge",
            f"viceroy_workspaces_storage_bytes {total_size}",
        ])

        return "\n".join(lines) + "\n"

    except Exception as exc:
        return f"# Error generating metrics: {exc}\n"


def _workspace_to_dict(ws: Workspace) -> dict[str, Any]:
    """Convert a Workspace to a JSON-serializable dict."""
    return {
        "task_id": ws.task_id,
        "status": ws.status.value,
        "tier": ws.tier,
        "created_at": ws.created_at.isoformat() if ws.created_at else None,
        "updated_at": ws.updated_at.isoformat() if ws.updated_at else None,
        "sandbox_id": ws.sandbox_id,
        "output_size_bytes": ws.output_size_bytes,
        "pinned": ws.pinned,
        "metadata": ws.metadata,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8091)
