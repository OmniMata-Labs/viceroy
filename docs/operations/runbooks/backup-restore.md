# Backup & Restore

## Purpose

Protect Viceroy data with regular backups and restore from backups when needed.

## When to Use

- Setting up scheduled backups after initial deployment
- Restoring a service after data loss
- Migrating data between hosts
- Pre-upgrade backup before major changes

## Prerequisites

- Viceroy deployed with backup component enabled (`components.backup.mode: internal`)
- For PBS: Proxmox Backup Server configured and reachable
- Sufficient storage for backup retention

---

## What Gets Backed Up

| Data                 | Method                      | Location                    |
|----------------------|-----------------------------|-----------------------------|
| VM disks             | Proxmox Backup Server (PBS) | PBS datastore               |
| LXC containers       | Proxmox Backup Server       | PBS datastore               |
| PostgreSQL databases | `pg_dump` via cron          | MinIO bucket                |
| Terraform state      | MinIO versioning            | MinIO bucket                |
| Workspace outputs    | Storage tier lifecycle      | MinIO / Backblaze           |
| config.yml + secrets | Git + SOPS                  | Git repository              |
| Ollama models        | Re-pullable from registry   | Not backed up (re-download) |

---

## Backup Procedures

### ZFS Snapshots (automatic)

ZFS datasets configured in `config.yml` are snapshotted automatically:

```bash
# Manual snapshot
ssh root@<proxmox-host> "zfs snapshot rpool/data/viceroy/workspaces@$(date +%Y%m%d)"

# List snapshots
ssh root@<proxmox-host> "zfs list -t snapshot -r rpool"
```

### PBS Backups (scheduled)

The backup playbook runs PBS backup jobs for all VMs and LXCs:

```bash
ansible-playbook ansible/playbooks/run_backup.yml
```

**Verify:** Backup completed:

```bash
# Check PBS web UI or via CLI
ssh root@<pbs-host> "proxmox-backup-client list --repository <datastore>"
```

### PostgreSQL Backups

Databases are backed up via `pg_dump`:

```bash
ssh ubuntu@<services-vm-ip> "docker compose exec postgresql pg_dumpall -U postgres" > backup_all_$(date +%Y%m%d).sql
```

Per-database backup:

```bash
ssh ubuntu@<services-vm-ip> "docker compose exec postgresql pg_dump -U postgres authentik" > authentik_$(date +%Y%m%d).sql
```

**Verify:** Backup file is non-empty:

```bash
wc -l backup_all_*.sql
```

### MinIO Bucket Backup

Back up MinIO data to a local directory or another S3 target:

```bash
# Using mc (MinIO Client)
mc mirror minio/viceroy-terraform-state /backup/minio/terraform-state
mc mirror minio/viceroy-workspaces /backup/minio/workspaces
```

---

## Restore Procedures

### Restore a VM from PBS

```bash
# List available backups
ssh root@<proxmox-host> "pvesh get /nodes/<node>/storage/<pbs-store>/content --content backup"

# Restore VM
ssh root@<proxmox-host> "qmrestore <backup-path> <vmid> --force"
```

### Restore an LXC from PBS

```bash
ssh root@<proxmox-host> "pct restore <vmid> <backup-path> --force"
```

### Restore PostgreSQL

Stop the dependent service, restore, restart:

```bash
# Stop services
ssh ubuntu@<services-vm-ip> "docker compose stop authentik-server authentik-worker"

# Restore database
cat authentik_backup.sql | ssh ubuntu@<services-vm-ip> "docker compose exec -T postgresql psql -U postgres authentik"

# Restart services
ssh ubuntu@<services-vm-ip> "docker compose start authentik-server authentik-worker"
```

**Verify:** Service health check passes after restore.

### Restore Terraform State

```bash
# Download from MinIO
mc cp minio/viceroy-terraform-state/terraform.tfstate terraform/

# Verify state is valid
cd terraform && terraform plan
```

### Restore ZFS Snapshot

```bash
# Stop services using the dataset
ssh root@<proxmox-host> "pct stop <vmid>"

# Rollback
ssh root@<proxmox-host> "zfs rollback rpool/data/viceroy/workspaces@<snapshot>"

# Restart
ssh root@<proxmox-host> "pct start <vmid>"
```

---

## Scheduled Backup Configuration

Set up automated backups via the Woodpecker pipeline or cron:

### Via Ansible

```bash
ansible-playbook ansible/playbooks/run_backup.yml --tags scheduled
```

This configures:

- Daily PBS backups at 02:00
- Daily PostgreSQL dumps at 01:00
- Weekly MinIO mirror at 03:00 Sunday

### Retention policy

Configured in `config.yml`:

```yaml
components:
  backup:
    internal:
      retention:
        daily: 7
        weekly: 4
        monthly: 3
```

Old backups are pruned automatically by PBS.

---

## After Completion

- [ ] Backup completed without errors
- [ ] Backup is readable and restorable (test periodically)
- [ ] Retention policy is configured
- [ ] Monitoring alerts are set for backup failures

## If Something Goes Wrong

### PBS backup fails

Check PBS storage space:

```bash
ssh root@<pbs-host> "df -h /backup"
```

Check PBS service:

```bash
ssh root@<pbs-host> "systemctl status proxmox-backup-proxy"
```

### PostgreSQL restore fails with "database in use"

Force disconnect all clients:

```bash
ssh ubuntu@<services-vm-ip> "docker compose exec postgresql psql -U postgres -c \"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'authentik' AND pid <> pg_backend_pid();\""
```

Then retry the restore.

### Backup file is corrupt

If a backup file is corrupt, try the next most recent backup. This is why retention keeps multiple copies.
