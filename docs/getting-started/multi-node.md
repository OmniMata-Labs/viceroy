# Multi-Node Deployment

Deploy Viceroy across multiple Proxmox hosts for increased capacity, redundancy, and GPU distribution.

---

## When to Use Multi-Node

- You have more than one physical server
- You need more GPU VRAM than a single card provides
- You want HA (high availability) for platform services
- You want to separate GPU workloads from platform services

---

## Differences from Single-Node

| Aspect             | Single-Node            | Multi-Node                        |
|--------------------|------------------------|-----------------------------------|
| Proxmox clustering | Disabled               | Required                          |
| Shared storage     | Not needed             | Required for VM migration         |
| Node targeting     | Everything on one host | GPU services pinned to GPU nodes  |
| Quorum             | N/A                    | Qdevice for 2-node, native for 3+ |
| Network            | All VLANs on one host  | VLANs span all hosts              |

---

## Prerequisites

Everything from [Prerequisites](prerequisites.md), plus:

- Two or more x86_64 machines with Proxmox VE 8.1+
- A shared storage backend (NFS, Ceph, or iSCSI) for VM migration
- Network connectivity between all nodes on management, services, and agent VLANs
- For 2-node clusters: an external qdevice host (a Raspberry Pi is sufficient)

---

## Cluster Configuration

Update `config.yml` for multi-node:

```yaml
viceroy:
  deployment_model: multi-node

infrastructure:
  proxmox:
    cluster:
      enabled: true
      name: "viceroy-cluster"
      links:
        - interface: "10.0.0.0/24"
          priority: 0
        # Second link recommended for redundancy:
        # - interface: "10.10.0.0/24"
        #   priority: 1

      quorum:
        # For 2 nodes, use qdevice to avoid split-brain:
        type: qdevice
        qdevice:
          host: "10.0.0.10"
          port: 5403

        # For 3+ nodes, native quorum is safe:
        # type: none

    nodes:
      - name: pve01
        address: "10.0.0.1"
        role: primary
        gpu: true

      - name: pve02
        address: "10.0.0.2"
        role: secondary
        gpu: false

    storage:
      pools:
        # Local storage per node
        - id: local-lvm
          type: lvmthin
          content: [images, rootdir]
          nodes: [pve01, pve02]
          tier: fast
          existing: true

        # Shared storage — required for multi-node
        - id: nfs-shared
          type: nfs
          nfs:
            server: "10.0.0.50"
            export: /export/pve
            options: "vers=4.1"
          content: [images, rootdir, backup]
          nodes: [pve01, pve02]
          tier: standard
          shared: true
```

---

## Node Placement

Viceroy places services based on their requirements:

| Service         | Placement       | Reason                          |
|-----------------|-----------------|---------------------------------|
| Ollama LXC      | GPU node only   | Requires GPU device passthrough |
| services-vm     | Any node        | No GPU dependency               |
| agents-vm       | Any node        | No GPU dependency               |
| DNS, Tailscale  | Any node        | Lightweight LXCs                |
| MinIO           | Any node        | Storage service                 |
| Agent sandboxes | Any node        | Created on demand               |

Only Ollama and GPU-dependent services are pinned to GPU nodes. Everything else uses `target_node = null`, allowing Proxmox to place VMs on any available node.

---

## Deployment Steps

The deployment process is identical to single-node with these differences:

### 1. Install Proxmox on all nodes

Install Proxmox on each machine. Use the same network configuration (bridges, VLANs) on every node.

### 2. Create the cluster

On the primary node:

```bash
pvecm create viceroy-cluster
```

On secondary nodes:

```bash
pvecm add 10.0.0.1
```

**Checkpoint:** Verify cluster status:

```bash
pvecm status
```

### 3. Set up shared storage

Configure your shared storage backend and add it to all Proxmox nodes. Verify it appears in `Datacenter → Storage` for all nodes.

### 4. Configure and deploy

```bash
cp config.yml.example config.yml
# Edit config.yml with multi-node settings as shown above

./setup.sh --validate
./setup.sh --generate
sops exec-env secrets/all.enc.env './setup.sh --deploy all'
```

### 5. Verify

```bash
./scripts/smoke_tests.sh
```

---

## Quorum

### Two-node clusters

Two nodes cannot achieve majority quorum on their own. A network partition leaves both nodes unable to determine which should remain active, causing split-brain.

**Solution:** Use a qdevice — a lightweight tiebreaker running on a third machine. A Raspberry Pi or any always-on Linux host is sufficient.

```yaml
quorum:
  type: qdevice
  qdevice:
    host: "10.0.0.10"
    port: 5403
```

The qdevice runs `corosync-qdevice`. Viceroy's Ansible roles install and configure it automatically.

See [ADR-010: Cluster Quorum](../architecture/decisions/ADR-010-cluster-quorum.md) for details.

### Three or more nodes

With three or more nodes, native corosync quorum works correctly. Set:

```yaml
quorum:
  type: none
```

---

## Adding Nodes Later

To add a node to an existing deployment:

1. Install Proxmox on the new machine
2. Join the cluster: `pvecm add <primary-ip>`
3. Add the node to `config.yml`:

    ```yaml
    nodes:
      # ... existing nodes ...
      - name: pve03
        address: "10.0.0.3"
        role: secondary
        gpu: false
    ```

4. Redeploy: `./setup.sh --deploy forge`

See [Add a Node](../operations/runbooks/add-a-node.md) for the complete procedure.

---

## Shared Storage Options

| Backend.  | Complexity | Performance | HA Support                |
|-----------|------------|-------------|---------------------------|
| NFS       | Low        | Moderate    | With redundant NFS server |
| Ceph.     | High       | High        | Built-in (3+ nodes)       |
| iSCSI     | Medium     | High        | Depends on target         |
| GlusterFS | Medium     | Moderate    | Built-in                  |

For most homelab deployments, NFS from a NAS is the simplest option. For production HA, Ceph with 3+ nodes is recommended.

---

## Next Steps

- [Add a Node](../operations/runbooks/add-a-node.md) — Expand your cluster
- [Backup & Restore](../operations/runbooks/backup-restore.md) — Protect your data
- [Config Organization](config-organization.md) — Split config across files
