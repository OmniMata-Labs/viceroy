#!/usr/bin/env python3
"""Viceroy NetBoot Provision API — models.

Pydantic models for the provisioning callback API.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ProvisionStatus(str, Enum):
    """Provisioning status for a node."""
    pending = "pending"
    booting = "booting"
    installing = "installing"
    configured = "configured"
    ready = "ready"
    failed = "failed"


class NodeRegistration(BaseModel):
    """Registration request from a newly booted node."""
    hostname: str = Field(..., description="Node hostname")
    mac_address: str = Field(..., description="Primary MAC address")
    ip_address: str = Field(..., description="Assigned IP address")
    serial_number: str = Field(default="", description="Hardware serial number")
    bmc_ip: str = Field(default="", description="BMC/IPMI IP address")


class NodeStatus(BaseModel):
    """Status update from a provisioning node."""
    hostname: str
    status: ProvisionStatus
    message: str = ""
    progress_percent: int = Field(default=0, ge=0, le=100)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class NodeInfo(BaseModel):
    """Complete node information as stored by the API."""
    hostname: str
    mac_address: str
    ip_address: str
    serial_number: str = ""
    bmc_ip: str = ""
    status: ProvisionStatus = ProvisionStatus.pending
    last_message: str = ""
    progress_percent: int = 0
    registered_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProvisionResponse(BaseModel):
    """Standard API response."""
    success: bool
    message: str
    data: Optional[dict[str, Any]] = None
