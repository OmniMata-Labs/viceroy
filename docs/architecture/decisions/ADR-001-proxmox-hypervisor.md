# ADR-001: Proxmox as Hypervisor

**Status:** Accepted
**Date:** 2024-10-15

## Context

Viceroy requires a hypervisor to manage virtual machines and containers on bare-metal hardware. The hypervisor must support both full VMs (for Docker-based services) and lightweight containers (for GPU workloads and infrastructure services). It must be API-driven for automation, support GPU passthrough, and be accessible to individuals and small teams without enterprise licensing costs.

## Decision Drivers

- Must be free to use for non-commercial deployments
- Must have a comprehensive API for Terraform and Ansible automation
- Must support both LXC containers and full VMs on the same host
- Must support GPU device passthrough for AI workloads
- Must support ZFS for storage management
- Must have an active community and ecosystem
- Must run on commodity hardware

## Options Considered

### Option A: Proxmox VE

Open-source virtualization platform based on KVM and LXC. Web UI included. API-driven. Free to use with optional subscription for enterprise repository access. Native ZFS support. Active community.

### Option B: VMware ESXi / vSphere

Industry-standard enterprise hypervisor. Mature, well-documented. However: Broadcom acquisition introduced restrictive licensing. Free ESXi tier discontinued. vSphere licensing costs are prohibitive for homelab/personal use. API is SOAP-based and complex. No native LXC support — everything must be a full VM.

### Option C: Raw KVM + libvirt

Maximum flexibility. No vendor lock-in. However: no web UI, no built-in cluster management, no integrated backup. Requires significantly more custom tooling to achieve what Proxmox provides out of the box. LXC management is separate from VM management.

### Option D: XCP-ng

Open-source fork of XenServer. Web UI via Xen Orchestra. However: smaller community than Proxmox. No native LXC support (uses full VMs only). GPU passthrough support is less mature. ZFS support is experimental.

## Decision

Use **Proxmox VE** as the hypervisor.

Proxmox provides the best combination of features for Viceroy's requirements: native support for both LXC and KVM, a comprehensive REST API, built-in ZFS support, GPU passthrough, and zero licensing cost. The API is well-suited for Terraform automation via the `bpg/proxmox` provider.

The dual LXC + VM model is critical for Viceroy's architecture: GPU workloads run in unprivileged LXC containers with device passthrough, while Docker-based platform services run in full VMs. This is not possible with ESXi or XCP-ng without running everything as heavyweight VMs.

## Consequences

### Positive

- Zero licensing cost for all deployment sizes
- Single platform manages both LXC and VM workloads
- Terraform provider (`bpg/proxmox`) enables full infrastructure-as-code
- Built-in web UI for manual management when needed
- ZFS integration for storage management and snapshots
- Active community with extensive documentation
- Proxmox Backup Server integrates natively for backups

### Negative

- Not as widely adopted in enterprise environments as VMware
- Proxmox-specific Terraform provider is less mature than AWS/Azure providers
- Users with existing VMware or Hyper-V infrastructure must add a Proxmox host or use a different infrastructure provider
- Cluster features require 3+ nodes for proper quorum (mitigated by ADR-010)

## References

- [Proxmox VE Documentation](https://pve.proxmox.com/wiki/Main_Page)
- [bpg/proxmox Terraform Provider](https://github.com/bpg/terraform-provider-proxmox)
- [Proxmox API Reference](https://pve.proxmox.com/pve-docs/api-viewer/)
