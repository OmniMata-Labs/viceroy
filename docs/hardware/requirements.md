# Hardware Requirements

Minimum and recommended hardware for running Viceroy at each deployment scale.

---

## Minimum Requirements

The absolute minimum to run Viceroy with local model inference:

| Component | Minimum |
|-----------|---------|
| **CPU** | x86_64, 8 cores |
| **RAM** | 32 GB |
| **Storage** | 256 GB SSD (boot + services) |
| **GPU** | NVIDIA GPU with 8+ GB VRAM |
| **Network** | 1 Gbps Ethernet |

Without a GPU, Viceroy runs in CPU-only mode. Local model inference is possible but very slow. Configure `gateway.routing.fallback_chain` to prefer commercial APIs in this case.

---

## By Deployment Model

### Single-Node

Everything runs on one machine.

| Component | Starter | Recommended | Performance |
|-----------|---------|-------------|-------------|
| **CPU** | 8 cores | 16 cores | 32+ cores |
| **RAM** | 32 GB | 64 GB | 128 GB |
| **Boot SSD** | 256 GB NVMe | 512 GB NVMe | 1 TB NVMe |
| **Data storage** | — | 1 TB HDD | 2+ TB SSD |
| **GPU** | RTX 3090 (24GB) | RTX 4090 (24GB) | A100 (80GB) |
| **Network** | 1 Gbps | 2.5 Gbps | 10 Gbps |

### Multi-Node (per node)

Distributed across 2+ machines.

| Component | Per GPU Node | Per Compute Node |
|-----------|-------------|-----------------|
| **CPU** | 8+ cores | 8+ cores |
| **RAM** | 32+ GB | 32+ GB |
| **Storage** | 256 GB NVMe | 256 GB NVMe |
| **GPU** | Required (NVIDIA) | Not required |
| **Network** | 1 Gbps (2.5 recommended) | 1 Gbps |

Plus shared storage accessible from all nodes (NFS, Ceph, or iSCSI).

---

## Storage Breakdown

How storage is used across the platform:

| Component | Typical Size | Location |
|-----------|-------------|----------|
| Proxmox OS | 30 GB | Boot drive |
| VM/LXC disk images | 50–200 GB | `local-lvm` or ZFS |
| Docker images + layers | 20–50 GB | services-vm |
| Ollama models | 5–80 GB per model | ZFS dataset |
| PostgreSQL databases | 5–50 GB | services-vm |
| Prometheus TSDB | 10–50 GB (30d retention) | services-vm |
| Loki logs | 10–100 GB (60d retention) | services-vm |
| Agent workspaces | 10 GB per active workspace | ZFS dataset |
| Packer templates | 5–20 GB | `local` |

**Total typical**: 150–600 GB for services, plus model storage.

---

## GPU Requirements

### Supported GPUs

Viceroy supports NVIDIA GPUs with CUDA compute capability 6.0+:

| Series | Cards | VRAM | Notes |
|--------|-------|------|-------|
| Consumer | RTX 3080, 3090, 4070, 4080, 4090 | 10–24 GB | Best value for homelab |
| Professional | RTX A4000, A5000, A6000 | 16–48 GB | ECC memory, multi-GPU certified |
| Data Center | A100, H100, L40 | 40–80 GB | Highest performance |

### Not Supported

- AMD GPUs (ROCm support is not implemented)
- Intel Arc GPUs
- NVIDIA GPUs below compute capability 6.0 (GTX 900 series and older)

### GPU Passthrough Requirements

For LXC GPU passthrough (Ollama):

- NVIDIA drivers installed on the Proxmox host
- `/dev/nvidia*` devices visible on the host
- Unprivileged LXC with device passthrough configured

Viceroy's Ansible roles handle driver installation and passthrough configuration automatically.

---

## Network Requirements

### Bandwidth

| Traffic | Bandwidth Need |
|---------|---------------|
| Model serving (inference) | Low (text tokens) |
| Model downloads | High (5–80 GB per model) |
| Workspace file transfer | Moderate |
| Monitoring metrics | Low |
| Log shipping | Low–Moderate |
| Cluster communication (corosync) | Low |

1 Gbps is sufficient for all workloads except initial model downloads, which benefit from faster connections.

### Latency

| Path | Acceptable Latency |
|------|-------------------|
| Within cluster | < 1 ms |
| To upstream DNS | < 50 ms |
| To commercial APIs | < 200 ms |
| To Tailscale relay | < 100 ms |

### IP Addresses Required

Three subnets, each /24 by default:

| Subnet | Addresses Used |
|--------|---------------|
| Management | 1 per Proxmox node + MinIO + PBS + DNS + Tailscale |
| Services | services-vm + agents-vm + per-service IPs |
| Agents | Dynamic allocation for sandboxes |

---

## Power and Cooling

GPU workloads generate significant heat:

| GPU | TDP | Typical Power Draw |
|-----|-----|-------------------|
| RTX 3090 | 350W | 200–300W under load |
| RTX 4090 | 450W | 300–400W under load |
| A100 80GB | 300W | 200–280W under load |

Ensure adequate cooling for sustained GPU operation. Consumer GPUs throttle at ~85°C. Viceroy's Watch layer alerts when GPU temperature exceeds the configured threshold.

---

## Next Steps

- [Hardware Tiers](tiers.md) — Detailed tier descriptions with model compatibility
- [Prerequisites](../getting-started/prerequisites.md) — Software requirements
- [Single-Node Deployment](../getting-started/single-node.md) — Get started
