# Prerequisites

Everything you need before installing Viceroy.

---

## Hardware

### Minimum (Tier 1 — Starter)

| Component | Requirement |
|-----------|-------------|
| **CPU** | x86_64, 8+ cores (Intel 12th gen or AMD Ryzen 5000+) |
| **RAM** | 32 GB |
| **Storage** | 500 GB NVMe SSD |
| **GPU** | NVIDIA RTX 3090 (24 GB VRAM) |
| **Network** | 1 Gbps Ethernet |

### Recommended (Tier 2)

| Component | Requirement |
|-----------|-------------|
| **CPU** | x86_64, 16+ cores |
| **RAM** | 64 GB |
| **Storage** | 1 TB NVMe SSD + 2 TB HDD for archives |
| **GPU** | NVIDIA RTX 4090 (24 GB VRAM) |
| **Network** | 2.5 Gbps Ethernet |

!!! note
    A GPU is not strictly required. Without one, Viceroy runs in CPU-only mode with significantly reduced model inference performance. Commercial API fallback can compensate for this.

See [Hardware Tiers](../hardware/tiers.md) for detailed tier descriptions and model compatibility.

---

## Operating System

One of:

- **Proxmox VE 8.1+** — Recommended. Viceroy manages everything from Proxmox down.
- **Ubuntu 24.04 LTS** — Viceroy installs Proxmox on top. Use this for bare-metal or NetBoot provisioning.
- **macOS (Apple Silicon)** — Limited standalone mode. See [Apple Silicon Standalone](apple-silicon-standalone.md).

---

## Software

Install these on the machine where you run the `setup.sh` bootstrap script (your workstation or the Proxmox host itself).

| Tool | Minimum Version | Purpose | Install |
|------|-----------------|---------|---------|
| **Python** | 3.10+ | Config validation, scripts | `apt install python3 python3-pip` |
| **Terraform** | 1.10.0+ | Infrastructure provisioning | [terraform.io/downloads](https://developer.hashicorp.com/terraform/install) |
| **Packer** | 1.11.0+ | VM image builds | [packer.io/downloads](https://developer.hashicorp.com/packer/install) |
| **Ansible** | 10.0+ (core 2.17+) | Configuration management | `pip install ansible` |
| **age** | any | Encryption keypair | `apt install age` or `brew install age` |
| **SOPS** | 3.8+ | Secrets encryption | [github.com/getsops/sops](https://github.com/getsops/sops/releases) |
| **git** | 2.30+ | Version control | `apt install git` |
| **jq** | 1.6+ | JSON processing | `apt install jq` |

### Verify installations

```bash
python3 --version       # 3.10+
terraform --version     # 1.10+
packer --version        # 1.11+
ansible --version       # 10+
age --version           # any
sops --version          # 3.8+
git --version           # 2.30+
```

### Python dependencies

```bash
pip install -r scripts/requirements.txt
```

This installs: PyYAML, jsonschema, boto3, psycopg2-binary, proxmoxer, httpx, fastapi, uvicorn, typer.

---

## Network

### IP addresses

Viceroy requires three non-overlapping subnets (configurable in `config.yml`):

| Network | Default CIDR | Purpose |
|---------|-------------|---------|
| Management | `10.0.0.0/24` | Proxmox hosts, MinIO, PBS, Tailscale |
| Services | `10.0.1.0/24` | All application services |
| Agents | `10.0.2.0/24` | Ephemeral sandbox containers |

Each Proxmox node needs a static IP in the management subnet. Service IPs are assigned in `config.yml`.

### Ports

The following ports must be accessible on the services VM:

| Port | Service | Notes |
|------|---------|-------|
| 22 | SSH | Management access |
| 80 | HTTP | Traefik (redirects to HTTPS) |
| 443 | HTTPS | Traefik (all web services) |

### Domain (optional but recommended)

A domain name enables:

- Valid TLS certificates via Let's Encrypt (DNS-01 challenge)
- Clean service URLs (e.g., `chat.yourdomain.com`)
- Authentik SSO across all services

Without a domain, services are accessible via IP addresses with self-signed certificates.

---

## SSH Key

Generate an SSH keypair for Viceroy to use when connecting to Proxmox hosts and VMs:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/viceroy -C "viceroy"
```

Add the public key to your Proxmox host's `authorized_keys` for the user Viceroy will connect as.

---

## Secrets

Viceroy requires an age keypair for encrypting secrets. See [Secrets Setup](secrets-setup.md) for detailed instructions.

Quick check — if you already have an age keypair:

```bash
ls ~/.config/sops/age/keys.txt
```

---

## Proxmox API Access

If deploying to an existing Proxmox installation, create an API token:

1. Log into the Proxmox web UI
2. Go to **Datacenter → Permissions → API Tokens**
3. Create a token for `root@pam` (or a dedicated user with PVEAdmin role)
4. Save the token ID and secret — you will add these to your secrets file

---

## Pre-flight Check

After installing all prerequisites, run Viceroy's built-in check:

```bash
./setup.sh --preflight
```

This verifies:

- All required tools are installed at correct versions
- SSH connectivity to Proxmox hosts
- age private key is accessible
- Python dependencies are available
- Config file is valid (if `config.yml` exists)

Fix any reported issues before proceeding to deployment.

---

## Next Steps

- [Secrets Setup](secrets-setup.md) — Generate encryption keys and configure secrets
- [Single-Node Deployment](single-node.md) — Deploy Viceroy on a single machine
- [Multi-Node Deployment](multi-node.md) — Deploy across multiple Proxmox hosts
