# ADR-006: Flexible Node Placement

**Status:** Accepted
**Date:** 2024-10-15

## Context

In a multi-node Proxmox deployment, services must be assigned to specific nodes. A rigid placement model (where every service is hardcoded to a specific node) is fragile — it requires reconfiguration when nodes are added or removed and prevents Proxmox's scheduler from making intelligent placement decisions.

However, GPU-dependent services **must** run on nodes with GPU hardware. There is no flexibility here — you cannot schedule Ollama to a node without an NVIDIA GPU.

## Decision Drivers

- Most services have no hardware affinity and can run on any node
- GPU services must be pinned to GPU-capable nodes
- Single-node deployments must work without any node targeting
- Adding a node should not require reassigning every service
- Proxmox HA features should be usable when applicable

## Options Considered

### Option A: Explicit node assignment for every service

Every service specifies which node it runs on in config.

Rejected: Operationally brittle. Adding a second node requires manually deciding which services to move. Removing a node requires reassigning all its services. Does not scale.

### Option B: Flexible placement with GPU pinning (chosen)

Set `target_node = null` for most services, allowing Proxmox to place them on any available node. Only GPU-dependent services (Ollama, DCGM exporter) are pinned to nodes where `gpu: true` in the node configuration.

### Option C: Proxmox HA groups

Use Proxmox HA resource groups to manage placement.

Rejected as the sole mechanism: HA groups require a 3+ node cluster with proper quorum. Single-node and two-node deployments cannot use HA groups. Viceroy should work from one node up. HA groups can be layered on top of the flexible placement model.

## Decision

Use **flexible node placement** with explicit pinning only for GPU-dependent services.

In Terraform, `target_node` is set as follows:
- Services requiring GPU: `target_node = <first node with gpu: true>`
- All other services: `target_node = null` (Proxmox schedules)

For single-node deployments, `target_node = null` is functionally equivalent to targeting the only node. No special casing required.

## Consequences

### Positive

- Single-node deployments work with zero node targeting configuration
- Adding a node automatically makes it available for Proxmox to schedule services onto
- Only two services need node pinning (Ollama and GPU monitoring), reducing configuration surface
- Compatible with Proxmox HA when clusters have 3+ nodes

### Negative

- Proxmox's automatic placement may not always be optimal — services could end up unevenly distributed
- Multi-node users who want explicit control must override `target_node` per-service
- Cannot guarantee co-location of services that benefit from proximity (e.g., LiteLLM near Ollama) without explicit pinning

## References

- [Proxmox VM Placement](https://pve.proxmox.com/wiki/Cluster_Manager)
- [Proxmox HA Manager](https://pve.proxmox.com/wiki/High_Availability)
