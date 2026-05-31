# ADR-007: Nomad Not Adopted

**Status:** Rejected
**Date:** 2024-10-15

## Context

HashiCorp Nomad is a workload orchestrator that can manage Docker containers, VMs, and system processes. It was evaluated as a potential orchestration layer for Viceroy's services, replacing or supplementing the Docker Compose + Proxmox API approach.

## Decision Drivers

- Viceroy manages approximately 20 services across two Docker Compose stacks, several LXC containers, and ephemeral sandboxes
- The orchestration layer must be operationally simple for solo operators and small teams
- Service definitions should be version-controlled and reproducible
- The solution must support GPU scheduling for AI workloads

## Options Considered

### Option A: Nomad for all orchestration

Replace Docker Compose with Nomad job definitions. Use Nomad's Docker driver for containerized services and its raw_exec driver for native services.

Rejected: Nomad adds significant operational complexity: a server cluster (3 nodes recommended), a Consul cluster for service discovery, a separate scheduler to understand and debug. For approximately 20 services, this is disproportionate overhead. Nomad's value proposition — multi-datacenter scheduling, rolling deployments, bin-packing — applies to much larger service fleets.

### Option B: Nomad for sandbox orchestration only

Use Docker Compose for platform services, Nomad for scheduling ephemeral agent sandboxes.

Rejected: This is a closer fit, as Nomad's batch job scheduling aligns with sandbox lifecycle. However, it still requires running a Nomad server and agent. The Proxmox API already provides everything needed for LXC sandbox management: create, start, stop, destroy, resource limits, and network configuration. Adding Nomad for this single use case introduces a component to maintain with insufficient benefit.

### Option C: Docker Compose + Proxmox API (chosen)

Use Docker Compose for containerized services on VMs. Use the Proxmox API (via `proxmoxer`) for LXC container management including sandboxes. No additional orchestration layer.

## Decision

**Do not adopt Nomad.** The combination of Docker Compose (for containerized services) and the Proxmox API (for LXC lifecycle management) is sufficient for Viceroy's current and projected scale.

Docker Compose provides:
- Declarative service definitions in version-controlled YAML
- Dependency ordering, health checks, and restart policies
- Simple updates: `docker compose pull && docker compose up -d`
- Familiar tooling with extensive community support

The Proxmox API provides:
- LXC create/start/stop/destroy with full resource control
- Network configuration via bridge assignment
- GPU device passthrough configuration
- Template-based cloning for fast provisioning

## Consequences

### Positive

- No additional infrastructure component to deploy, monitor, and maintain
- Docker Compose is familiar to most operators — lower learning curve
- Proxmox API is already required for VM management — no new dependency for sandbox orchestration
- Simpler debugging: `docker compose logs` and `pct list` vs Nomad job status/allocation inspection

### Negative

- No automatic bin-packing or rescheduling across nodes (manual placement via `target_node`)
- No built-in rolling deployments (handled by Woodpecker pipeline: snapshot → update → healthcheck → rollback)
- Docker Compose is limited to a single host per stack — scaling a service requires architectural changes
- If Viceroy grows to manage 100+ services, this decision should be revisited

## References

- [HashiCorp Nomad](https://www.nomadproject.io/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Proxmox API](https://pve.proxmox.com/pve-docs/api-viewer/)
