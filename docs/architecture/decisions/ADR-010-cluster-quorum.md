# ADR-010: Cluster Quorum Strategy

**Status:** Accepted
**Date:** 2024-10-15

## Context

Proxmox VE uses corosync for cluster communication, which requires a quorum (majority vote) to allow cluster operations. Different cluster sizes have different quorum characteristics, and Viceroy must support deployments ranging from a single node to multi-node clusters. This ADR supersedes ADR-008 and provides a unified quorum strategy.

## Decision Drivers

- Single-node deployments are the most common use case and must work without clustering overhead
- Two-node clusters are common in homelabs and have inherent quorum limitations
- Three+ node clusters should use standard quorum for reliability
- The default configuration must be safe and functional without expert knowledge
- Shared storage configurations have stricter quorum requirements than local-only storage

## Options Considered

### Option A: Require minimum 3 nodes for any cluster

Reject deployments with fewer than 3 nodes.

Rejected: Excludes the majority of Viceroy's target audience. Most homelab users start with one node.

### Option B: Single strategy for all sizes

Apply the same quorum configuration regardless of node count.

Rejected: A configuration that works for single-node (no cluster) does not apply to three-node clusters, and vice versa. Different cluster sizes have fundamentally different quorum mechanics.

### Option C: Size-appropriate quorum strategy (chosen)

Define a specific quorum strategy for each supported cluster size, with single-node as the default.

## Decision

Support three cluster configurations with size-appropriate quorum strategies:

### Single Node (default, recommended for most users)

```yaml
infrastructure:
  proxmox:
    cluster:
      enabled: false
```

- No clustering configured. No corosync, no quorum concerns.
- All services run on the single node.
- This is the default and recommended configuration for personal use.
- Simplest to set up, operate, and troubleshoot.

### Two Nodes

```yaml
infrastructure:
  proxmox:
    cluster:
      enabled: true
      quorum:
        type: none  # or qdevice
```

When `quorum.type: none`: corosync is configured with `expected_votes=1`. If one node fails, the surviving node continues operating. **Risk**: if the network partitions (both nodes up, cannot communicate), both nodes may believe they have quorum. This is acceptable when no shared storage is in use.

When `quorum.type: qdevice`: a third machine (can be a Raspberry Pi) acts as a tiebreaker voter. Proper quorum semantics are maintained. **Recommended** when shared storage (NFS, Ceph) is in use, as split-brain writes could cause data corruption.

`validate_config.py` emits a warning when two nodes are configured without a QDevice:

```
WARNING: Two-node cluster without QDevice. Split-brain risk on network partition.
         See docs/architecture/decisions/ADR-010-cluster-quorum.md
         Add quorum.type: qdevice or accept the risk for local-storage-only deployments.
```

### Three+ Nodes

Standard corosync quorum. A majority of nodes must be available for the cluster to operate. No special configuration required. This is the only configuration that supports Proxmox HA (automatic VM failover).

## Consequences

### Positive

- Single-node deployments work out of the box with zero cluster configuration
- Two-node deployments have a documented, validated path with clear risk communication
- Three+ node deployments use standard, well-understood quorum
- `validate_config.py` catches risky configurations and provides actionable guidance
- Users are not forced into cluster complexity before they need it

### Negative

- Two-node clusters with `expected_votes=1` have theoretical split-brain risk
- Single-node deployments have no high availability — node failure means total downtime
- Adding clustering to an existing single-node deployment requires migration planning
- QDevice adds a hardware dependency for reliable two-node clusters

## References

- [Proxmox Cluster Manager](https://pve.proxmox.com/wiki/Cluster_Manager)
- [Corosync QDevice](https://pve.proxmox.com/wiki/Cluster_Manager#_corosync_external_vote_support)
- [ADR-008: Two-Node Cluster Quorum](ADR-008-two-node-cluster-quorum.md) (superseded)
