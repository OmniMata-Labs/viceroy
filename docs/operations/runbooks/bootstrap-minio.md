# Bootstrap MinIO

## Purpose

Create the MinIO LXC container manually before Terraform can run. This solves the chicken-and-egg problem: Terraform needs an S3 backend for state, but Terraform is how we normally create infrastructure.

## When to Use

- First-time Viceroy deployment (Phase 6: Deploy Foundation)
- Rebuilding after disaster recovery with no existing MinIO
- Migrating Terraform state to a new MinIO instance

## Prerequisites

- Proxmox host is running and accessible via SSH
- `config.yml` configured with MinIO IP and credentials
- LXC template downloaded (Ubuntu 24.04)

---

## Steps

### 1. Download the LXC template

```bash
ssh root@<proxmox-host> "pveam update && pveam download local ubuntu-24.04-standard_24.04-2_amd64.tar.zst"
```

**Verify:** Template is available:

```bash
ssh root@<proxmox-host> "pveam list local | grep ubuntu-24.04"
```

### 2. Create the MinIO LXC

```bash
ssh root@<proxmox-host> "pct create 200 local:vztmpl/ubuntu-24.04-standard_24.04-2_amd64.tar.zst \
  --hostname minio \
  --cores 2 \
  --memory 2048 \
  --rootfs local-lvm:20 \
  --net0 name=eth0,bridge=vmbr0,ip=10.0.0.20/24,gw=10.0.0.254 \
  --unprivileged 1 \
  --features nesting=1 \
  --start 1"
```

Adjust the VMID (200), IP, gateway, and storage to match your `config.yml`.

**Verify:** Container is running:

```bash
ssh root@<proxmox-host> "pct status 200"
```

### 3. Install MinIO

```bash
ssh root@<proxmox-host> "pct exec 200 -- bash -c '
  apt update && apt install -y curl
  curl -O https://dl.min.io/server/minio/release/linux-amd64/minio
  chmod +x minio
  mv minio /usr/local/bin/
  useradd -r -s /sbin/nologin minio-user
  mkdir -p /data/minio
  chown minio-user:minio-user /data/minio
'"
```

### 4. Configure MinIO systemd service

```bash
ssh root@<proxmox-host> "pct exec 200 -- bash -c 'cat > /etc/systemd/system/minio.service << EOF
[Unit]
Description=MinIO Object Storage
After=network-online.target
Wants=network-online.target

[Service]
User=minio-user
Group=minio-user
Environment=MINIO_ROOT_USER=\${MINIO_ACCESS_KEY}
Environment=MINIO_ROOT_PASSWORD=\${MINIO_SECRET_KEY}
EnvironmentFile=/etc/default/minio
ExecStart=/usr/local/bin/minio server /data/minio --console-address \":9001\"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF'"
```

### 5. Set MinIO credentials

```bash
# Decrypt to get the actual values
MINIO_AK=$(sops --decrypt --extract '["MINIO_ACCESS_KEY"]' secrets/all.enc.env 2>/dev/null || echo "minioadmin")
MINIO_SK=$(sops --decrypt --extract '["MINIO_SECRET_KEY"]' secrets/all.enc.env 2>/dev/null || echo "minioadmin")

ssh root@<proxmox-host> "pct exec 200 -- bash -c 'cat > /etc/default/minio << EOF
MINIO_ROOT_USER=${MINIO_AK}
MINIO_ROOT_PASSWORD=${MINIO_SK}
EOF
chmod 600 /etc/default/minio'"
```

### 6. Start MinIO

```bash
ssh root@<proxmox-host> "pct exec 200 -- systemctl daemon-reload && pct exec 200 -- systemctl enable --now minio"
```

**Verify:** MinIO is healthy:

```bash
curl -f http://10.0.0.20:9000/minio/health/live
```

### 7. Create required buckets

Install the MinIO client and create buckets:

```bash
ssh root@<proxmox-host> "pct exec 200 -- bash -c '
  curl -O https://dl.min.io/client/mc/release/linux-amd64/mc
  chmod +x mc
  mv mc /usr/local/bin/
  mc alias set local http://localhost:9000 \${MINIO_ROOT_USER} \${MINIO_ROOT_PASSWORD}
  mc mb local/viceroy-terraform-state --ignore-existing
  mc mb local/viceroy-workspaces --ignore-existing
  mc mb local/viceroy-loki --ignore-existing
  mc versioning enable local/viceroy-terraform-state
'"
```

**Verify:** Buckets exist:

```bash
ssh root@<proxmox-host> "pct exec 200 -- mc ls local/"
```

### 8. Initialize Terraform backend

Now Terraform can initialize with MinIO as its S3 backend:

```bash
cd terraform
terraform init
```

**Verify:** Terraform initializes without errors and state is stored in MinIO.

---

## After Completion

- [ ] MinIO LXC is running and healthy
- [ ] All required buckets are created
- [ ] Terraform state bucket has versioning enabled
- [ ] `terraform init` succeeds with the MinIO backend
- [ ] MinIO credentials are in the encrypted secrets file

## If Something Goes Wrong

### MinIO fails to start

Check the journal:

```bash
ssh root@<proxmox-host> "pct exec 200 -- journalctl -u minio -n 30"
```

Common issues: wrong data directory permissions, port conflict, invalid credentials.

### Terraform cannot connect to MinIO

Verify the backend configuration in `terraform/backend.tf` matches the MinIO endpoint:

```hcl
backend "s3" {
  endpoint = "http://10.0.0.20:9000"
  bucket   = "viceroy-terraform-state"
  key      = "terraform.tfstate"
  # ...
}
```

Ensure the IP matches the MinIO LXC's IP.

### Bucket creation fails

If `mc` commands fail, verify the alias is set correctly:

```bash
ssh root@<proxmox-host> "pct exec 200 -- mc admin info local"
```
