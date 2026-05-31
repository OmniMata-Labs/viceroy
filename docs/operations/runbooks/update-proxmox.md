# Update Proxmox

## Purpose

Safely update Proxmox VE packages on host nodes.

## When to Use

- Security patches are available for the Proxmox host
- Proxmox VE minor or major version upgrade
- Kernel updates are available
- Scheduled maintenance window

## Prerequisites

- SSH access to all Proxmox hosts
- No running Packer builds
- For multi-node: update one node at a time to maintain availability
- Backup or snapshot of critical VMs

---

## Steps

### 1. Check current version

```bash
ssh root@<proxmox-host> "pveversion -v"
```

**Verify:** Note the current version for rollback reference.

### 2. Check for running workloads

```bash
ssh root@<proxmox-host> "qm list && pct list"
```

For multi-node clusters, migrate VMs off the node being updated:

```bash
# List VMs on this node
ssh root@<proxmox-host> "qm list"

# Migrate a VM to another node
ssh root@<proxmox-host> "qm migrate <vmid> <target-node> --online"
```

**Verify:** No critical VMs remain on the node (or all are migrated).

### 3. Take a snapshot

```bash
# Snapshot the root filesystem if on ZFS
ssh root@<proxmox-host> "zfs snapshot rpool/ROOT/pve-1@pre-update"
```

### 4. Update packages

```bash
ssh root@<proxmox-host> "apt update && apt list --upgradable"
```

Review the list of upgradable packages. Then apply:

```bash
ssh root@<proxmox-host> "apt upgrade -y"
```

**Verify:** No errors in the upgrade output.

### 5. Check if a reboot is required

```bash
ssh root@<proxmox-host> "[ -f /var/run/reboot-required ] && echo 'Reboot required' || echo 'No reboot needed'"
```

Kernel updates require a reboot. If a reboot is needed:

```bash
ssh root@<proxmox-host> "reboot"
```

Wait for the host to come back:

```bash
until ssh root@<proxmox-host> "pveversion" 2>/dev/null; do
  sleep 10
  echo "Waiting for host..."
done
```

### 6. Verify services

```bash
ssh root@<proxmox-host> "systemctl status pvedaemon pveproxy pvestatd"
```

**Verify:** All Proxmox services are active.

### 7. Verify cluster health (multi-node only)

```bash
ssh root@<proxmox-host> "pvecm status"
```

**Verify:** All nodes show as online, quorum is established.

### 8. Run smoke tests

```bash
./scripts/smoke_tests.sh --phase forge
```

**Verify:** All forge tests pass.

### 9. Repeat for additional nodes

For multi-node clusters, repeat steps 2–8 for each node, one at a time.

---

## After Completion

- [ ] All nodes running the updated version
- [ ] Cluster quorum maintained
- [ ] All VMs and LXCs running
- [ ] Smoke tests pass on all phases
- [ ] Migrated VMs moved back to their original nodes (if desired)

## If Something Goes Wrong

### Node fails to boot after kernel update

Access the node via IPMI/iDRAC/iLO console and select the previous kernel from the GRUB menu.

If on ZFS, roll back the root filesystem:

```bash
# From recovery console or another node
zfs rollback rpool/ROOT/pve-1@pre-update
reboot
```

### Cluster loses quorum

If a node fails during update and quorum is lost:

```bash
# On a surviving node, force quorum (DANGEROUS — use only if certain the other node is down)
pvecm expected 1
```

Fix the failed node, then rejoin the cluster.

### VMs fail to start after reboot

Check if GPU passthrough devices are still available:

```bash
ls -la /dev/nvidia*
```

If NVIDIA drivers were updated, they may need to be reloaded:

```bash
modprobe -r nvidia_uvm nvidia_drm nvidia_modeset nvidia
modprobe nvidia
```
