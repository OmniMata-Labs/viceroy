# Add a Node

## Purpose

Add a new Proxmox host to an existing Viceroy deployment.

## When to Use

- Expanding compute capacity
- Adding GPU resources to the cluster
- Distributing workloads across more hardware
- Replacing a failed node

## Prerequisites

- New machine with Proxmox VE 8.1+ installed
- Network connectivity to existing nodes on all three VLANs
- Static IP assigned in the management subnet
- SSH key deployed to the new node
- If using shared storage: new node can access the shared storage backend

---

## Steps

### 1. Install Proxmox on the new node

Install Proxmox VE on the new machine. Ensure:

- Hostname is unique (e.g., `pve03`)
- IP is within `network.management.cidr`
- Same bridge names as existing nodes (`vmbr0`, `vmbr1`, `vmbr2`)

**Verify:** Proxmox web UI accessible at `https://<new-ip>:8006`

### 2. Deploy SSH key

```bash
ssh-copy-id -i ~/.ssh/viceroy.pub root@<new-node-ip>
```

**Verify:** Passwordless SSH works:

```bash
ssh -i ~/.ssh/viceroy root@<new-node-ip> "hostname"
```

### 3. Join the Proxmox cluster

On the new node:

```bash
pvecm add <primary-node-ip>
```

**Verify:** Cluster status shows the new node:

```bash
ssh root@<primary-node-ip> "pvecm status"
```

### 4. Update config.yml

Add the new node to the nodes list:

```yaml
infrastructure:
  proxmox:
    nodes:
      - name: pve01
        address: "10.0.0.1"
        role: primary
        gpu: true
      - name: pve02
        address: "10.0.0.2"
        role: secondary
        gpu: false
      - name: pve03               # ← New node
        address: "10.0.0.3"
        role: secondary
        gpu: false                 # Set true if this node has a GPU
```

Update storage pools if the new node has its own local storage:

```yaml
    storage:
      pools:
        - id: local-lvm
          type: lvmthin
          content: [images, rootdir]
          nodes: [pve01, pve02, pve03]   # ← Add new node
```

### 5. Validate configuration

```bash
./setup.sh --validate
```

**Verify:** Validation passes.

### 6. Regenerate configs

```bash
./setup.sh --generate
```

This updates:

- Ansible inventory to include the new node
- Terraform variables
- Prometheus scrape targets

### 7. Run Ansible on the new node

```bash
sops exec-env secrets/all.enc.env \
  'ansible-playbook ansible/playbooks/bootstrap.yml --limit pve03'
```

This applies:

- Common role (packages, SSH, NTP, firewall)
- Proxmox-host role (repos, GPU drivers if applicable, ZFS datasets)

**Verify:** Ansible completes with no errors.

### 8. Run Terraform

```bash
cd terraform
sops exec-env ../secrets/all.enc.env 'terraform apply'
```

Terraform will plan any new resources that should run on the new node.

**Verify:** `terraform plan` shows expected changes.

### 9. Update monitoring

The new node is automatically added to Prometheus scrape targets via the regenerated config. Restart Prometheus to pick up the new target:

```bash
ssh ubuntu@<services-vm-ip> "docker compose restart prometheus"
```

**Verify:** New node appears as a target in Prometheus/Grafana.

### 10. Run smoke tests

```bash
./scripts/smoke_tests.sh --phase forge
```

**Verify:** All tests pass.

---

## After Completion

- [ ] New node appears in Proxmox cluster status
- [ ] Ansible roles applied successfully
- [ ] Node appears in Prometheus monitoring
- [ ] Shared storage is accessible from the new node
- [ ] GPU passthrough works (if applicable)
- [ ] Config changes committed to version control

## If Something Goes Wrong

### Cluster join fails

Check that the new node can reach the primary node on the corosync port:

```bash
ssh root@<new-node-ip> "nc -zv <primary-ip> 5405"
```

Ensure no firewall blocks UDP ports 5404–5405.

### Quorum lost after adding node

Adding a node temporarily changes quorum requirements. For a 2-node cluster becoming 3-node, quorum goes from requiring 1 (with qdevice) to requiring 2.

If quorum is lost:

```bash
pvecm expected 2
```

### GPU not detected on new node

Install NVIDIA drivers via the Ansible role:

```bash
ansible-playbook ansible/playbooks/bootstrap.yml --limit pve03 --tags gpu
```

Verify:

```bash
ssh root@<new-node-ip> "nvidia-smi"
```
