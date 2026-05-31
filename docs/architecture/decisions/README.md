# Architecture Decision Records

This directory contains Architecture Decision Records (ADRs) for the Viceroy project. ADRs document significant architectural decisions, the context that led to them, the options considered, and the consequences of the decision.

## Format

Each ADR follows this structure:

- **Status** — `Accepted`, `Rejected`, `Superseded by ADR-XXX`, or `Planned`
- **Date** — When the decision was made
- **Context** — The situation and forces at play
- **Decision Drivers** — Key requirements that influenced the decision
- **Options Considered** — Each option with reasoning for acceptance or rejection
- **Decision** — What was decided
- **Consequences** — Positive and negative outcomes
- **References** — Links to relevant documentation or discussions

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [ADR-001](ADR-001-proxmox-hypervisor.md) | Proxmox as Hypervisor | Accepted |
| [ADR-002](ADR-002-lxc-vs-docker-placement.md) | LXC vs Docker Placement | Accepted |
| [ADR-003](ADR-003-litellm-proxy-layer.md) | LiteLLM Proxy Layer | Accepted |
| [ADR-004](ADR-004-minio-terraform-state.md) | MinIO for Terraform State | Accepted |
| [ADR-005](ADR-005-sops-age-secrets.md) | SOPS + age for Secrets | Accepted |
| [ADR-006](ADR-006-flexible-node-placement.md) | Flexible Node Placement | Accepted |
| [ADR-007](ADR-007-nomad-not-adopted.md) | Nomad Not Adopted | Rejected |
| [ADR-008](ADR-008-two-node-cluster-quorum.md) | Two-Node Cluster Quorum | Superseded by ADR-010 |
| [ADR-009](ADR-009-sandbox-persistence.md) | Sandbox Persistence | Accepted |
| [ADR-010](ADR-010-cluster-quorum.md) | Cluster Quorum Strategy | Accepted |
| [ADR-011](ADR-011-source-available-license.md) | Source-Available License | Accepted |
| [ADR-012](ADR-012-platform-not-toolkit.md) | Platform, Not Toolkit | Accepted |
| [ADR-013](ADR-013-kubernetes-deployment.md) | Kubernetes Deployment | Planned |

## Creating a New ADR

1. Copy the template below
2. Number sequentially (`ADR-014-...`)
3. Fill in all sections — do not leave placeholders
4. Add an entry to the index table above
5. Commit with message `docs: add ADR-014 <title>`

### Template

```markdown
# ADR-NNN: Title

**Status:** Accepted | Rejected | Superseded by ADR-XXX | Planned
**Date:** YYYY-MM-DD

## Context

[What is the situation? What forces are at play?]

## Decision Drivers

- [Driver 1]
- [Driver 2]

## Options Considered

### Option A: [Name]

[Description and analysis]

### Option B: [Name]

[Description and analysis]

## Decision

[What was decided and why]

## Consequences

### Positive

- [Consequence]

### Negative

- [Consequence]

## References

- [Link or citation]
```
