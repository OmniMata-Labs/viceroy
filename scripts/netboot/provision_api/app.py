#!/usr/bin/env python3
"""Viceroy NetBoot Provision API — FastAPI callback receiver.

Receives provisioning status updates from nodes during unattended installation.
Tracks node state and provides a status dashboard endpoint.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from models import (
    NodeInfo,
    NodeRegistration,
    NodeStatus,
    ProvisionResponse,
    ProvisionStatus,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Viceroy Provision API",
    description="NetBoot provisioning callback receiver",
    version="1.0.0",
)

# In-memory node registry (stateless between restarts — intentional)
_nodes: dict[str, NodeInfo] = {}


@app.post("/api/v1/nodes/register", response_model=ProvisionResponse)
async def register_node(registration: NodeRegistration) -> ProvisionResponse:
    """Register a newly booted node."""
    hostname = registration.hostname

    if hostname in _nodes:
        # Update existing registration
        _nodes[hostname].ip_address = registration.ip_address
        _nodes[hostname].mac_address = registration.mac_address
        _nodes[hostname].bmc_ip = registration.bmc_ip
        _nodes[hostname].serial_number = registration.serial_number
        _nodes[hostname].updated_at = datetime.utcnow()
        _nodes[hostname].status = ProvisionStatus.booting
        logger.info("Re-registered node: %s", hostname)
    else:
        _nodes[hostname] = NodeInfo(
            hostname=registration.hostname,
            mac_address=registration.mac_address,
            ip_address=registration.ip_address,
            serial_number=registration.serial_number,
            bmc_ip=registration.bmc_ip,
            status=ProvisionStatus.booting,
        )
        logger.info("Registered new node: %s (%s)", hostname, registration.ip_address)

    return ProvisionResponse(
        success=True,
        message=f"Node {hostname} registered",
        data={"hostname": hostname, "status": "booting"},
    )


@app.post("/api/v1/nodes/{hostname}/status", response_model=ProvisionResponse)
async def update_status(hostname: str, status_update: NodeStatus) -> ProvisionResponse:
    """Update provisioning status for a node."""
    if hostname not in _nodes:
        raise HTTPException(status_code=404, detail=f"Node {hostname} not registered")

    node = _nodes[hostname]
    node.status = status_update.status
    node.last_message = status_update.message
    node.progress_percent = status_update.progress_percent
    node.updated_at = datetime.utcnow()

    logger.info(
        "Node %s: %s (%d%%) — %s",
        hostname, status_update.status.value,
        status_update.progress_percent, status_update.message,
    )

    return ProvisionResponse(
        success=True,
        message=f"Status updated for {hostname}",
    )


@app.get("/api/v1/nodes", response_model=list[NodeInfo])
async def list_nodes() -> list[NodeInfo]:
    """List all registered nodes and their status."""
    return list(_nodes.values())


@app.get("/api/v1/nodes/{hostname}", response_model=NodeInfo)
async def get_node(hostname: str) -> NodeInfo:
    """Get detailed status for a specific node."""
    if hostname not in _nodes:
        raise HTTPException(status_code=404, detail=f"Node {hostname} not found")
    return _nodes[hostname]


@app.get("/api/v1/status")
async def provision_status() -> dict[str, Any]:
    """Get overall provisioning status summary."""
    by_status: dict[str, int] = {}
    for node in _nodes.values():
        status = node.status.value
        by_status[status] = by_status.get(status, 0) + 1

    total = len(_nodes)
    ready = by_status.get("ready", 0)

    return {
        "total_nodes": total,
        "ready": ready,
        "pending": total - ready,
        "by_status": by_status,
        "all_ready": total > 0 and ready == total,
    }


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8090)
