# ADR-002: LXC vs Docker Placement

**Status:** Accepted
**Date:** 2024-10-15

## Context

Viceroy deploys a mix of GPU-accelerated model serving, native system services (DNS, VPN), and containerized application services. A placement decision is needed: which workloads run in LXC containers, which in Docker containers on VMs, and why.

Additionally, OpenHands (the AI agent runtime) requires access to a Docker daemon to spawn its own containers. This Docker access must be isolated from platform services.

## Decision Drivers

- GPU device passthrough must be reliable and simple to configure
- DNS and Tailscale require native systemd service management
- Platform services benefit from Docker Compose's orchestration and networking
- OpenHands needs Docker socket access but must not be able to affect platform containers
- The attack surface of AI agent workloads is high — isolation is critical

## Options Considered

### Option A: Everything in Docker on a single VM

All services including Ollama run as Docker containers on one VM. GPU passthrough via NVIDIA Container Toolkit.

Rejected: Docker GPU passthrough adds a layer of complexity and failure modes compared to LXC device passthrough. A single Docker daemon means OpenHands could interfere with platform services. DNS and Tailscale have awkward network requirements in Docker (host networking, TUN devices).

### Option B: Everything in LXC

Each service gets its own LXC container running the service natively.

Rejected: Managing 20+ individual LXC containers with native service installations is operationally complex. Docker Compose provides superior orchestration for stateless application services. No benefit to running PostgreSQL or Grafana natively when Docker is simpler.

### Option C: Hybrid — LXC for hardware/system services, Docker for applications (chosen)

- Ollama in LXC with GPU device passthrough
- DNS and Tailscale in LXC as native systemd services
- MinIO in LXC as a native binary
- All application services in Docker Compose on services-vm
- OpenHands in Docker on a separate agents-vm

## Decision

Use the **hybrid placement model**:

| Workload | Placement | Reason |
|----------|-----------|--------|
| Ollama | Unprivileged LXC with `/dev/nvidia*` device passthrough | GPU passthrough is simpler and more reliable at the LXC level than Docker |
| Technitium DNS | Unprivileged LXC, native systemd | Needs to bind port 53 and manage system DNS |
| Tailscale | Unprivileged LXC, native systemd | Needs TUN device and network namespace control |
| MinIO | Unprivileged LXC, native binary | Infrastructure service, should not depend on Docker |
| Platform services | Docker Compose on services-vm | Docker Compose orchestration, shared networking, simple updates |
| OpenHands | Docker Compose on agents-vm | Needs Docker socket access, isolated from platform services |
| Agent sandboxes | Ephemeral unprivileged LXCs | Created via Proxmox API, destroyed on completion |

The agents-vm runs a **separate Docker daemon** from services-vm. This ensures that OpenHands's Docker socket access (required for spawning agent containers) cannot list, stop, or otherwise affect platform service containers.

## Consequences

### Positive

- GPU passthrough is a simple device mount, not a Docker runtime configuration
- Ollama runs as a native binary with direct GPU access — no container overhead for inference
- DNS and Tailscale work naturally as systemd services
- Docker Compose provides a clean operational model for application services
- OpenHands is fully isolated from platform services at the Docker daemon level
- Agent sandboxes get Proxmox-level isolation (separate kernel, unprivileged UID mapping)

### Negative

- Two different container technologies (LXC and Docker) means two sets of operational knowledge
- LXC containers require Ansible roles for native service management, while Docker services are managed via compose files — different update patterns
- agents-vm consumes resources even when no agent tasks are running
- GPU cannot be shared between LXC and Docker on the same host without MIG (not supported on consumer GPUs)

## References

- [Proxmox LXC Documentation](https://pve.proxmox.com/wiki/Linux_Container)
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/)
- [Proxmox GPU Passthrough](https://pve.proxmox.com/wiki/PCI_Passthrough)
