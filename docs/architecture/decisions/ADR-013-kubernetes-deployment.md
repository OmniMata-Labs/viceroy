# ADR-013: Kubernetes Deployment

**Status:** Planned (not implemented in v1)
**Date:** 2024-10-15

## Context

Kubernetes is a common deployment target in enterprise environments. Users with existing Kubernetes clusters may want to deploy Viceroy's services there instead of on Proxmox VMs. The question is whether Viceroy should support Kubernetes as an infrastructure provider in v1.

## Decision Drivers

- Enterprise users often have Kubernetes infrastructure already in place
- Proxmox and Kubernetes serve different architectural layers
- Supporting Kubernetes well requires significant design work, particularly for the sandbox architecture
- The Docker Compose services are already container-based and structurally portable
- Community demand for Kubernetes support is anticipated

## Options Considered

### Option A: Full Kubernetes support in v1

Implement Kubernetes as a first-class infrastructure provider alongside Proxmox.

Rejected for v1: The effort required to properly support Kubernetes is substantial. The following components would need to change:

| Component | Proxmox | Kubernetes Equivalent |
|-----------|---------|----------------------|
| Docker Compose | compose.yml | Helm charts / Kustomize |
| LXC sandboxes | Proxmox API | gVisor / Kata Containers / KubeVirt |
| GPU passthrough | LXC device mount | NVIDIA device plugin + node selectors |
| Traefik on VM | Docker container | Kubernetes Ingress controller |
| Docker volumes | Bind mounts | PersistentVolumeClaims |
| Network isolation | nftables per-LXC | NetworkPolicy |

The sandbox architecture is the most significant challenge. Ephemeral LXC containers with Proxmox-level network isolation (per-container nftables, separate kernel, unprivileged UID mapping) do not have a direct Kubernetes equivalent. Kubernetes sandboxing options (gVisor, Kata Containers) have different security properties and operational characteristics.

Attempting to ship both Proxmox and Kubernetes support in v1 would delay the release and result in two half-finished implementations.

### Option B: No Kubernetes support, no plan

Reject Kubernetes and focus exclusively on Proxmox.

Rejected: Ignoring Kubernetes would limit Viceroy's applicability and miss a clear community need. Even without implementation, the architecture should be designed with Kubernetes portability in mind.

### Option C: Design for Kubernetes, implement later (chosen)

Do not implement Kubernetes in v1, but explicitly design the architecture to be Kubernetes-portable. Document the extension points. Provide a clear implementation roadmap for community contributors.

## Decision

Kubernetes is **not implemented in v1**. It is explicitly designed as a **future community extension**.

### What is done in v1

1. `kubernetes` is accepted as a valid value for `infrastructure.provider` in `config.yml`
2. `validate_config.py` returns a clear, helpful error when `provider: kubernetes` is set:
   ```
   infrastructure.provider: kubernetes is planned but not yet implemented.
   See docs/deployment/kubernetes.md for the implementation roadmap.
   Supported providers: proxmox, vsphere, hyperv, aws, azure, gcp, bare_metal
   ```
3. Docker Compose service definitions are deliberately kept portable — each service is a single container with clear environment variables, health checks, and volume mounts, making conversion to Kubernetes Deployments straightforward
4. The `config.yml.example` includes a commented `kubernetes` section documenting planned configuration fields

### Implementation path for community

1. Add Kubernetes-specific Terraform modules (or Helm charts) for each service
2. Implement a Kubernetes sandbox provider using gVisor or Kata Containers
3. Replace `sandbox_create.py` Proxmox API calls with Kubernetes API calls
4. Replace nftables network isolation with Kubernetes NetworkPolicy
5. Map storage tiers to PersistentVolumeClaims and StorageClasses

## Consequences

### Positive

- v1 ships with a complete, well-tested Proxmox implementation instead of two half-finished implementations
- The architecture is explicitly designed with Kubernetes portability in mind
- Users who set `provider: kubernetes` get a clear error with a link to documentation, not a confusing failure
- Community contributors have a documented path to add Kubernetes support
- Docker Compose services are structurally portable to Kubernetes Deployments

### Negative

- Users with Kubernetes-only infrastructure cannot use Viceroy in v1
- Community perception may be that Viceroy is "Proxmox-only" despite the design intent
- The gap between "designed for" and "implemented" may frustrate early adopters

## References

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [gVisor](https://gvisor.dev/) — sandbox runtime for Kubernetes
- [Kata Containers](https://katacontainers.io/) — lightweight VM-based containers
- [NVIDIA GPU Operator](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/)
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
