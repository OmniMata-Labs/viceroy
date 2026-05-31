# Rollback

## Purpose

Reverse a failed deployment and restore the previous working state.

## When to Use

- A deployment fails partway through and services are degraded
- Smoke tests fail after a deployment
- A new version introduces regressions
- An urgent rollback is needed during an incident

## Prerequisites

- A pre-deployment snapshot or backup exists (created by the deploy pipeline or manually)
- SSH access to Proxmox hosts and VMs
- Knowledge of which phase failed

---

## Steps

### 1. Identify the failure

Check which phase failed and what state the system is in:

```bash
# Check the most recent deploy output
cat .bootstrap-state

# Check service health
./scripts/smoke_tests.sh
```

**Verify:** You know which services are affected and when the last good state was.

### 2. Determine rollback strategy

| Failure Type                | Rollback Strategy                     |
|-----------------------------|---------------------------------------|
| Docker image issue          | Roll back `versions.yml` and redeploy |
| Terraform state issue       | Restore from MinIO backup             |
| Ansible configuration issue | Re-run with previous config           |
| VM/LXC corruption           | Restore from Proxmox snapshot         |
| Database migration issue    | Restore database from backup          |

### 3a. Docker image rollback

Revert `versions.yml` to the last known good state:

```bash
git checkout HEAD~1 -- versions.yml
./setup.sh --generate
```

Pull and restart with previous images:

```bash
ssh ubuntu@<services-vm-ip> "cd /opt/viceroy && docker compose pull && docker compose up -d"
```

**Verify:** `docker compose ps` shows all services running.

### 3b. Proxmox snapshot rollback

List available snapshots:

```bash
ssh root@<proxmox-host> "zfs list -t snapshot"
# or
ssh root@<proxmox-host> "qm listsnapshot <vmid>"
```

Restore the VM snapshot:

```bash
ssh root@<proxmox-host> "qm rollback <vmid> <snapshot-name>"
ssh root@<proxmox-host> "qm start <vmid>"
```

**Verify:** VM starts and services respond.

### 3c. Terraform state rollback

If Terraform state is corrupted, restore from MinIO backup:

```bash
# List state backups in MinIO
mc ls minio/viceroy-terraform-state/

# Copy the backup state
mc cp minio/viceroy-terraform-state/terraform.tfstate.backup terraform/terraform.tfstate

# Re-init Terraform
cd terraform && terraform init
```

### 4. Use the rollback playbook

For a comprehensive automated rollback:

```bash
ansible-playbook ansible/playbooks/rollback.yml \
  --extra-vars "rollback_to=<snapshot-name>"
```

This playbook:

1. Stops affected services
2. Restores VM/LXC snapshots
3. Restarts services
4. Runs health checks

### 5. Verify recovery

```bash
./scripts/smoke_tests.sh
```

**Verify:** All tests pass.

---

## After Completion

- [ ] All services are healthy
- [ ] Smoke tests pass
- [ ] Root cause of the failure is understood
- [ ] A fix is planned before the next deployment attempt
- [ ] Incident documented (if applicable)

## If Something Goes Wrong

### No snapshot available

If no snapshot exists, you need to redeploy from scratch using the last known good configuration:

1. Revert all config files to the last good commit
2. Re-run `./setup.sh --generate`
3. Re-run `./setup.sh --deploy all`

### Database is inconsistent after rollback

If VM snapshots rolled back the database but application state is ahead:

1. Stop all services that use the database
2. Restore the database from the most recent backup
3. Restart services

```bash
# PostgreSQL restore example
ssh ubuntu@<services-vm-ip> "docker compose exec -T postgresql pg_restore -c -d <dbname> < /backup/latest.dump"
```

### Partial rollback needed

If only one service needs rollback, target just that service:

```bash
# Roll back only Open WebUI image
docker compose pull open-webui
docker compose up -d open-webui
```
