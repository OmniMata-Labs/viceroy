# Single-Node Deployment

Deploy all of Viceroy on a single Proxmox host. This is the recommended starting point.

---

## What You Get

A single machine running:

- **Forge**: Proxmox hypervisor managing all containers and VMs
- **Gateway**: Ollama (GPU-accelerated), LiteLLM, Open WebUI
- **Agent**: OpenHands with sandboxed LXC execution environments
- **Studio**: Coder with AI-assisted development workspaces
- **Watch**: Prometheus, Grafana, Loki monitoring stack

---

## Phase 0: Install Proxmox

If you already have Proxmox VE 8.1+ installed, skip to Phase 1.

1. Download the Proxmox VE ISO from [proxmox.com/downloads](https://www.proxmox.com/en/downloads)
2. Flash to USB: `dd if=proxmox-ve_8.*.iso of=/dev/sdX bs=1M status=progress`
3. Boot from USB and follow the installer
4. Choose ZFS (mirror recommended if you have two drives) or ext4
5. Set a static IP in your management subnet (e.g., `10.0.0.1/24`)
6. Complete installation and reboot

**Checkpoint:** Access the Proxmox web UI at `https://<your-ip>:8006`

---

## Phase 1: Prepare the Bootstrap Machine

This can be the Proxmox host itself or a separate workstation with network access to the host.

### Install prerequisites

```bash
# On Ubuntu/Debian
apt update && apt install -y python3 python3-pip git jq curl age

# Install Terraform
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
apt update && apt install terraform packer

# Install Ansible
pip install ansible

# Install SOPS
curl -LO https://github.com/getsops/sops/releases/download/v3.9.0/sops-v3.9.0.linux.amd64
chmod +x sops-v3.9.0.linux.amd64 && sudo mv sops-v3.9.0.linux.amd64 /usr/local/bin/sops
```

### Clone the repository

```bash
git clone https://github.com/OmniMata-Labs/viceroy.git
cd viceroy
pip install -r scripts/requirements.txt
```

### Generate SSH key

```bash
ssh-keygen -t ed25519 -f ~/.ssh/viceroy -C "viceroy"
ssh-copy-id -i ~/.ssh/viceroy.pub root@10.0.0.1
```

**Checkpoint:** Verify SSH works without a password:

```bash
ssh -i ~/.ssh/viceroy root@10.0.0.1 "hostname"
```

---

## Phase 2: Configure Secrets

Follow the [Secrets Setup](secrets-setup.md) guide to create your age keypair and encrypted secrets file.

**Checkpoint:** Verify decryption works:

```bash
sops --decrypt secrets/all.enc.env | grep -c "="
# Should output a number > 0
```

---

## Phase 3: Create config.yml

```bash
cp config.yml.example config.yml
```

Edit `config.yml` with your deployment-specific values. Key settings for single-node:

```yaml
viceroy:
  name: viceroy
  domain: ai.local          # Or your real domain
  deployment_model: single-node

infrastructure:
  provider: proxmox
  proxmox:
    subscription:
      enterprise: false     # Use community repos
    cluster:
      enabled: false        # Single node, no clustering
    nodes:
      - name: pve01         # Must match your Proxmox hostname
        address: "10.0.0.1" # Your Proxmox host IP
        role: primary
        gpu: true            # Set false if no GPU

hardware:
  tier: 1
  gpu:
    vendor: nvidia           # Or "none"
    vram_gb: 24
```

Review all sections and adjust IPs, models, and resource allocations to match your hardware.

---

## Phase 4: Validate Configuration

```bash
./setup.sh --validate
```

This runs `validate_config.py` which checks:

- Network CIDRs do not overlap
- All service IPs are within their VLAN
- Model VRAM requirements fit your GPU
- Required fields are present
- Referenced nodes exist
- Dependencies between components are satisfied

**Checkpoint:** Output shows `✓ Validation passed`

Fix any errors before proceeding. Common issues:

| Error | Fix |
|-------|-----|
| "Node address not in management CIDR" | Ensure node IP is within `network.management.cidr` |
| "Model exceeds available VRAM" | Remove large models or increase `hardware.gpu.vram_gb` |
| "No primary node defined" | Set `role: primary` on one node |

---

## Phase 5: Generate Downstream Configs

```bash
./setup.sh --generate
```

This produces:

- `terraform/environments/production.auto.tfvars`
- `ansible/inventory/hosts.yml`
- `ansible/inventory/group_vars/all.yml`
- Rendered service configuration templates

**Checkpoint:** Verify generated files:

```bash
ls terraform/environments/production.auto.tfvars
ls ansible/inventory/hosts.yml
```

---

## Phase 6: Deploy Foundation

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy foundation'
```

This phase:

1. Configures the Proxmox host (repos, packages, GPU drivers, ZFS datasets)
2. Deploys DNS (Technitium)
3. Deploys Tailscale
4. Bootstraps MinIO (see [Bootstrap MinIO](../operations/runbooks/bootstrap-minio.md))
5. Initializes Terraform state backend
6. Deploys the services VM and agents VM
7. Installs Docker on both VMs

**Checkpoint:** Run foundation smoke tests:

```bash
./scripts/smoke_tests.sh --phase foundation
```

Expected: DNS resolves, Traefik responds, Tailscale connected, MinIO healthy.

!!! warning "MinIO bootstrap"
    MinIO is the chicken-and-egg problem. It must exist before Terraform can store state, but Terraform manages everything else. The foundation phase handles this automatically by creating the MinIO LXC via the Proxmox API before initializing Terraform.

---

## Phase 7: Deploy Forge

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy forge'
```

This phase:

1. Builds Packer base images (base, GPU, service, workspace)
2. Applies Terraform configuration for all LXCs and VMs
3. Runs Ansible roles for common configuration, Docker, and base services

**Checkpoint:**

```bash
./scripts/smoke_tests.sh --phase forge
```

Expected: SSH to all nodes works, Proxmox API reachable, all VMs and LXCs running.

---

## Phase 8: Deploy Gateway

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy gateway'
```

This phase:

1. Deploys Ollama on the GPU LXC
2. Pulls configured models
3. Deploys LiteLLM on the services VM
4. Deploys Open WebUI on the services VM
5. Configures Authentik SSO for Gateway services

**Checkpoint:**

```bash
./scripts/smoke_tests.sh --phase gateway
```

Expected: Ollama API responds, LiteLLM health OK, a test model inference succeeds.

!!! note "Model download time"
    First-time model pulls can take 10–30 minutes depending on model size and network speed. The `llama3.1:8b` model is approximately 4.7 GB.

---

## Phase 9: Deploy Remaining Layers

Deploy Agent, Studio, and Watch:

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy agent'
sops exec-env secrets/all.enc.env './setup.sh --deploy studio'
sops exec-env secrets/all.enc.env './setup.sh --deploy watch'
```

Or deploy everything at once:

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy all'
```

**Final checkpoint:**

```bash
./scripts/smoke_tests.sh
```

This runs all phase tests. All must pass.

---

## After Deployment

### Access your services

| Service | URL | Purpose |
|---------|-----|---------|
| Open WebUI | `https://chat.<domain>` | AI chat interface |
| Grafana | `https://watch.<domain>` | Monitoring dashboards |
| Coder | `https://studio.<domain>` | Dev workspaces |
| Authentik | `https://auth.<domain>` | Identity management |
| Gitea | `https://code.<domain>` | Git hosting |
| n8n | `https://automate.<domain>` | Workflow automation |

### First-time setup

1. Log into Authentik at `https://auth.<domain>` with the admin credentials from your secrets file
2. Open WebUI is available immediately — start a conversation to verify model inference
3. Create your first Coder workspace from the Studio dashboard
4. Check Grafana for system health

See [First Run](../operations/runbooks/first-run.md) for the complete post-deployment checklist.

---

## Troubleshooting

### "Connection refused" on service URLs

Traefik may still be starting. Wait 60 seconds and retry. Check:

```bash
ssh root@10.0.0.1 "docker -H ssh://ubuntu@10.0.1.5 ps"
```

### GPU not detected by Ollama

Verify GPU passthrough on the Proxmox host:

```bash
ls /dev/nvidia*
```

Verify inside the Ollama LXC:

```bash
pct exec <vmid> -- nvidia-smi
```

### Terraform state errors

If Terraform state is corrupted, the MinIO backend may not be healthy:

```bash
curl -f http://10.0.0.20:9000/minio/health/live
```

---

## Next Steps

- [First Run](../operations/runbooks/first-run.md) — Post-deployment checklist
- [Add a Model](../operations/runbooks/add-a-model.md) — Pull additional models
- [Config Organization](config-organization.md) — Advanced config patterns
