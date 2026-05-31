"""Viceroy domain models.

Pure data classes with no I/O, no provider dependencies, and no imports
outside stdlib and typing. These define the contracts used across the
entire workspace lifecycle system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class WorkspaceStatus(str, Enum):
    """Lifecycle status of a workspace."""

    running = "running"
    complete = "complete"
    error = "error"
    orphaned = "orphaned"


class ConversationStatus(str, Enum):
    """Status of the Open WebUI conversation linked to a workspace."""

    active = "active"
    closed = "closed"
    deleted = "deleted"
    unknown = "unknown"


@dataclass
class Workspace:
    """A workspace record in the metadata database.

    Tracks the lifecycle of a single agent task's file output, from
    creation through archival tiers to eventual deletion.
    """

    task_id: str
    status: WorkspaceStatus
    tier: str
    created_at: datetime
    updated_at: datetime
    conversation_id: Optional[str] = None
    conversation_status: ConversationStatus = ConversationStatus.unknown
    pinned: bool = False
    output_size_bytes: int = 0
    location_key: Optional[str] = None
    sandbox_id: Optional[str] = None
    policy_history: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    last_accessed_at: Optional[datetime] = None


@dataclass
class WorkspaceAccess:
    """An access log entry for a workspace."""

    task_id: str
    accessed_at: datetime
    access_type: str  # "read", "write", "download", "api"
    details: Optional[str] = None


@dataclass
class TierConfig:
    """Configuration for a single storage tier."""

    name: str
    display_name: str
    provider: str
    config: dict[str, Any]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PolicyMatch:
    """Resolved context passed to policy evaluation.

    Built from the workspace record plus live queries (e.g. conversation
    status from Open WebUI).
    """

    task_id: str
    status: WorkspaceStatus
    tier: str
    pinned: bool
    conversation_status: ConversationStatus
    has_conversation_id: bool
    age_days: float
    last_accessed_days: Optional[float]
    output_size_bytes: int
    current_tier: str


@dataclass
class Policy:
    """A workspace retention policy rule.

    Policies are evaluated top-to-bottom. First match wins.
    """

    name: str
    match: dict[str, Any]
    action: str  # "retain", "transition", "delete"
    to_tier: Optional[str] = None
