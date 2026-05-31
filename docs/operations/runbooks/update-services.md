# Update Services

## Purpose

Update Docker images for Viceroy platform services to newer versions.

## When to Use

- Renovate opens a PR with version bumps
- A security advisory affects a running image
- You want features from a newer release
- Scheduled maintenance window

## Prerequisites

- SSH access to services-vm and agents-vm
- Current deployment is healthy (`./scripts/smoke_tests.sh` passes)
- Backup taken or snapshots available

---

## Steps

### 1. Update versions.yml

Edit `versions.yml` with the new image versions:

```yaml
images:
  open_webui: "ghcr.io/open-webui/open-webui:v0.4.0"  # was v0.3.35
```

Or if Renovate created a PR, review and merge it.

### 2. Validate

```bash
./setup.sh --validate
```

**Verify:** Validation passes with the new versions.

### 3. Take a snapshot

Before updating, snapshot the services VM:

```bash
# ZFS snapshot
ssh root@<proxmox-host> "zfs snapshot rpool/data/vm-<vmid>-disk-0@pre-update"

# Or Proxmox snapshot
ssh root@<proxmox-host> "qm snapshot <vmid> pre-update"
```

**Verify:** Snapshot exists:

```bash
ssh root@<proxmox-host> "zfs list -t snapshot | grep pre-update"
```

### 4. Regenerate configs

```bash
./setup.sh --generate
```

### 5. Pull new images

```bash
ssh ubuntu@<services-vm-ip> "cd /opt/viceroy && docker compose pull"
ssh ubuntu@<agents-vm-ip> "cd /opt/viceroy && docker compose pull"
```

**Verify:** New image digests are downloaded (output shows "Pull complete" for new layers).

### 6. Restart services

```bash
ssh ubuntu@<services-vm-ip> "cd /opt/viceroy && docker compose up -d"
ssh ubuntu@<agents-vm-ip> "cd /opt/viceroy && docker compose up -d"
```

Docker Compose recreates only containers whose images changed.

### 7. Wait for health checks

```bash
sleep 60
```

### 8. Run smoke tests

```bash
./scripts/smoke_tests.sh
```

**Verify:** All tests pass.

---

## After Completion

- [ ] All services respond to health checks
- [ ] Smoke tests pass
- [ ] Grafana shows no error spikes
- [ ] Commit `versions.yml` changes
- [ ] Remove old snapshots after confirming stability (wait 24–48 hours)

## If Something Goes Wrong

### A service fails to start

Check logs:

```bash
ssh ubuntu@<services-vm-ip> "docker compose logs <service-name> --tail 50"
```

### Database migration fails

Some services run migrations on startup. If a migration fails:

1. Check the service logs for the specific error
2. Restore the database from backup if needed
3. Roll back to the previous image version

### Rolling back

Restore the pre-update snapshot:

```bash
ssh root@<proxmox-host> "zfs rollback rpool/data/vm-<vmid>-disk-0@pre-update"
```

Revert `versions.yml` to the previous versions and redeploy:

```bash
git checkout versions.yml
./setup.sh --generate
ssh ubuntu@<services-vm-ip> "cd /opt/viceroy && docker compose pull && docker compose up -d"
```

Or use the rollback playbook:

```bash
ansible-playbook ansible/playbooks/rollback.yml
```
