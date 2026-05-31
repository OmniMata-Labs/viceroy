# ADR-008: Two-Node Cluster Quorum

**Status:** Superseded by [ADR-010](ADR-010-cluster-quorum.md)
**Date:** 2024-10-15

## Context

Proxmox uses corosync for cluster communication, which requires a quorum (majority of nodes) to operate. A two-node cluster has no majority when one node fails — both nodes have exactly one vote, and neither constitutes a majority of two. This causes a split-brain scenario where both nodes fence themselves.

This ADR was the initial analysis of the two-node problem. It has been superseded by ADR-010, which provides a comprehensive quorum strategy for all cluster sizes.

## Decision Drivers

- Two-node clusters are common in homelab environments
- Node failure should not take down the entire cluster
- The solution must be simple to configure and operate
- Data integrity must not be compromised by split-brain scenarios

## Options Considered

### Option A: External quorum device (QDevice)

A lightweight third-party voter (e.g., a Raspberry Pi) that provides a tiebreaker vote. When one node fails, the surviving node plus the QDevice form a majority.

Pros: Proper quorum semantics. Low resource requirements for the QDevice. Well-supported by corosync.
Cons: Requires a third machine. Adds a dependency for cluster operation.

### Option B: Force quorum with `expected_votes=1`

Configure corosync to treat a single vote as sufficient for quorum. When one node fails, the surviving node continues operating.

Pros: No additional hardware. Simple configuration.
Cons: If the network partitions (both nodes are up but cannot communicate), both believe they have quorum — potential split-brain. Acceptable when shared storage is not in use.

## Decision

For two-node clusters without shared storage, use `expected_votes=1` to allow single-node operation on failure. Document the split-brain risk clearly.

For two-node clusters with shared storage (Ceph, NFS), strongly recommend a QDevice to prevent data corruption from split-brain writes.

**This decision was later expanded and replaced by ADR-010**, which covers single-node, two-node, and multi-node quorum strategies in a unified framework.

## Consequences

See [ADR-010](ADR-010-cluster-quorum.md) for the complete analysis.

## References

- [Proxmox Cluster Manager](https://pve.proxmox.com/wiki/Cluster_Manager)
- [Corosync QDevice](https://pve.proxmox.com/wiki/Cluster_Manager#_corosync_external_vote_support)
- [ADR-010: Cluster Quorum Strategy](ADR-010-cluster-quorum.md)
