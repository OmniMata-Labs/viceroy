# Disaster Recovery

## Purpose

Rebuild a Viceroy deployment from scratch after a catastrophic failure — total host loss, unrecoverable corruption, or infrastructure migration.

## When to Use

- All Proxmox hosts are lost or unrecoverable
- Storage is irreparably corrupted
- Migrating to entirely new hardware
- Fire, flood, or other physical disaster

## Prerequisites

You need at least these three things to recover:

1. **`config.yml`** — Your deployment configuration (should be in version control)
2. **`secrets/all.enc.env`** — Your encrypted secrets file (should be in version control)
3. **age private key** — `~/.config/sops/age/keys.txt` (stored in your password manager or offline backup)

With these three, you can rebuild everything. Data recovery (databases, workspaces) additionally requires backups.

---

## Steps

### 1. Assess the damage

Determine what is recoverable:

| Component      | Recoverable From                             |
|----------------|----------------------------------------------|
| Configuration  | Git repository (config.yml + secrets)        |
| Infrastructure | Terraform state in MinIO (if MinIO survives) |
| Databases      | PBS backup or offsite PostgreSQL dump        |
| Workspaces     | MinIO / Backblaze tiers (if configured)      |
| Models         | Re-pull from Ollama registry                 |
| Docker images  | Re-pull from container registries            |

### 2. Prepare new hardware

Install Proxmox on the new hardware. Follow [Prerequisites](../../getting-started/prerequisites.md) and the Proxmox installation steps in [Single-Node](../../getting-started/single-node.md).

**Verify:** Proxmox web UI is accessible.

### 3. Restore the Viceroy repository

```bash
git clone https://github.com/OmniMata-Labs/viceroy.git
cd viceroy
```

Or restore from your backup if using a private repository.

### 4. Restore secrets

Place your age private key:

```bash
mkdir -p ~/.config/sops/age/
# Copy keys.txt from your backup
cp /backup/age-keys.txt ~/.config/sops/age/keys.txt
chmod 600 ~/.config/sops/age/keys.txt
```

**Verify:** Secrets decrypt:

```bash
sops --decrypt secrets/all.enc.env | head -3
```

### 5. Update config.yml for new hardware

If hardware has changed (new IPs, different node names), update `config.yml`:

```yaml
infrastructure:
  proxmox:
    nodes:
      - name: pve01-new       # New hostname
        address: "10.0.0.1"   # May have changed
        role: primary
        gpu: true
```

### 6. Validate and generate

```bash
pip install -r scripts/requirements.txt
./setup.sh --validate
./setup.sh --generate
```

**Verify:** Validation passes.

### 7. Bootstrap MinIO first

MinIO must exist before Terraform can initialize. See [Bootstrap MinIO](bootstrap-minio.md).

### 8. Deploy foundation

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy foundation'
```

If Terraform state was lost (MinIO was destroyed), Terraform starts fresh. This is safe — it creates all resources from scratch.

**Verify:** Foundation smoke tests pass:

```bash
./scripts/smoke_tests.sh --phase foundation
```

### 9. Deploy remaining layers

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy forge'
sops exec-env secrets/all.enc.env './setup.sh --deploy gateway'
sops exec-env secrets/all.enc.env './setup.sh --deploy agent'
sops exec-env secrets/all.enc.env './setup.sh --deploy studio'
sops exec-env secrets/all.enc.env './setup.sh --deploy watch'
```

**Verify:** Each phase's smoke tests pass.

### 10. Restore data

#### PostgreSQL databases

If you have a database backup:

```bash
cat backup_all.sql | ssh ubuntu@<services-vm-ip> "docker compose exec -T postgresql psql -U postgres"
```

Services will pick up the restored data on their next restart:

```bash
ssh ubuntu@<services-vm-ip> "docker compose restart"
```

#### Workspace data

If workspace data was in MinIO or Backblaze (object-store or offsite tiers), it is still available. The workspace database needs to be restored from backup or rebuilt:

```bash
python3 scripts/restore_snapshot.py --config config.yml --rebuild-index
```

#### Models

Models are re-pulled during the gateway deployment. If you are in an air-gapped environment, restore from your model cache.

---

## Recovery Time Estimates

These depend heavily on hardware, network speed, and data volume:

| Phase                      | Typical Duration    |
|----------------------------|---------------------|
| Proxmox installation       | 15–30 min           |
| Foundation deployment      | 20–40 min           |
| Forge (Packer + Terraform) | 30–60 min           |
| Gateway (model pulls)      | 10–30 min per model |
| Agent + Studio + Watch     | 15–30 min           |
| Database restore           | 5–30 min            |
| Total                      | 2–4 hours.          |

---

## After Completion

- [ ] All services respond to health checks
- [ ] All smoke tests pass
- [ ] Database data is restored and consistent
- [ ] Users can log in via Authentik
- [ ] Model inference works
- [ ] Monitoring shows all targets as up
- [ ] Backups are reconfigured and running

## If Something Goes Wrong

### Age key is lost

Without the age private key, encrypted secrets cannot be decrypted. You must:

1. Generate a new age keypair
2. Recreate all secrets from memory or other records
3. Re-encrypt with the new key
4. Update `.sops.yaml` with the new public key

### Terraform state exists but hardware changed

If MinIO survived but hardware addresses changed:

```bash
cd terraform
# Remove resources that no longer exist
terraform state rm proxmox_vm_qemu.services_vm
# Re-apply to create new resources
terraform apply
```

### Some services start but database is empty

Services that require database data (Authentik, Gitea, etc.) will show setup wizards or errors if the database is empty. Restore the database backup before using these services.
