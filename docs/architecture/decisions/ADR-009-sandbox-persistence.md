# ADR-009: Sandbox Persistence

**Status:** Accepted
**Date:** 2024-10-15

## Context

When an AI agent completes a task in an ephemeral sandbox, the sandbox LXC container is destroyed. Without a persistence mechanism, all outputs (generated code, reports, data) would be lost. Users need to retrieve agent outputs after sandbox destruction, and the system needs a lifecycle for managing accumulated workspace data over time.

## Decision Drivers

- Agent outputs must survive sandbox destruction
- Storage consumption must be bounded — workspaces cannot grow indefinitely
- Users must be able to pin important workspaces to prevent automatic cleanup
- The lifecycle should be policy-driven and configurable, not hardcoded
- Multiple storage backends must be supported (local disk, S3-compatible, offsite)
- The default behavior must be safe — never delete data without clear policy authorization

## Options Considered

### Option A: No persistence

Sandbox outputs are lost when the container is destroyed. Users must extract outputs manually before destruction.

Rejected: Fundamentally unusable for an autonomous agent platform. Agents complete tasks asynchronously — users are not always watching when a task finishes.

### Option B: Persist everything forever on local disk

All workspace outputs are kept on local disk indefinitely.

Rejected: Unbounded storage growth. A busy agent system generating 10GB of output per day would fill any reasonable disk within weeks. No answer for multi-tier storage.

### Option C: Tiered storage with policy-driven lifecycle (chosen)

Workspace outputs persist through a tiered storage system managed by a janitor process. Policies defined in `config.yml` determine when workspaces transition between tiers.

## Decision

Workspace data persists after sandbox destruction via a **tiered storage lifecycle**:

1. **Primary** — fast local storage (NVMe). Active workspaces live here.
2. **Nearline** — compressed local archive. Closed or stale workspaces.
3. **Object-store** — S3-compatible (MinIO). Deleted or old workspaces.
4. **Offsite** — remote S3 (Backblaze B2, etc.). Long-term archive.
5. **Discarded** — trash tier with configurable grace period before permanent deletion.

The **workspace janitor** (`workspace_janitor.py`) evaluates all workspaces against policies and transitions them between tiers. Policies are evaluated top-to-bottom, first match wins. A workspace matching no policy is **retained** — the default is always safety.

Key behaviors:

- **Pinned workspaces** are never moved or deleted, regardless of any policy
- **Transition is atomic**: store to destination, then delete from source. On failure, rollback — never leave data in an inconsistent state
- **Pressure response**: when disk usage exceeds configurable thresholds, the janitor accelerates transitions (moves data to cheaper storage, never deletes)
- **Grace period**: workspaces in the discarded tier are permanently deleted only after the grace period expires (default: 30 days)

## Consequences

### Positive

- Agent outputs survive sandbox destruction reliably
- Storage growth is bounded by policy — workspaces automatically transition to cheaper tiers
- Users can pin critical workspaces for indefinite retention
- The provider pattern means any S3-compatible store can serve as a storage tier
- First-match-wins policy evaluation is simple to understand and debug
- Default-retain behavior means data is never lost due to misconfiguration

### Negative

- The janitor adds operational complexity — it must run reliably (systemd timer)
- Policy misconfiguration could leave data in expensive tiers longer than intended
- Cross-tier transitions take time and bandwidth (especially local → S3)
- The workspace database must be backed up — losing it means losing the mapping between task IDs and storage locations

## References

- [Workspace Management Runbook](../../operations/runbooks/workspace-management.md)
- [Storage Provider Extension Guide](../../development/extending/storage-providers.md)
