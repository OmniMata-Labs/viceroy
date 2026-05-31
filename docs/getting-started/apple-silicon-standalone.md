# Apple Silicon Standalone

Run Viceroy components natively on an Apple Silicon Mac without Proxmox.

---

## Limitations

!!! warning "Limited Support"
    Apple Silicon standalone mode is experimental. It supports local model serving and a subset of platform services but does not provide:

    - LXC sandbox isolation (no Proxmox)
    - GPU passthrough (uses Metal/Core ML via Ollama)
    - Full infrastructure automation (no Terraform/Packer)
    - Agent sandbox creation
    - NetBoot provisioning

    For full Viceroy functionality, use [Apple Silicon Hybrid](apple-silicon-hybrid.md) or a Proxmox-based deployment.

---

## What Works

| Component | Status | Notes |
|-----------|--------|-------|
| Ollama | Native | Runs natively with Metal acceleration |
| LiteLLM | Docker | Via Docker Desktop |
| Open WebUI | Docker | Via Docker Desktop |
| Prometheus + Grafana | Docker | Via Docker Desktop |
| Coder | Not supported | Requires Proxmox for workspace VMs |
| OpenHands | Docker | Without sandbox isolation |
| Authentik | Docker | Via Docker Desktop |

---

## Prerequisites

- Apple Silicon Mac (M1/M2/M3/M4) with 16 GB+ unified memory
- macOS 14 (Sonoma) or later
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed
- [Homebrew](https://brew.sh/) installed

---

## Setup

### Install Ollama

```bash
brew install ollama
```

Start Ollama:

```bash
ollama serve
```

Pull your first model:

```bash
ollama pull llama3.1:8b
```

**Checkpoint:** Verify Ollama is running:

```bash
curl http://localhost:11434/api/tags
```

### Install remaining tools

```bash
brew install age sops jq python@3.12
pip3 install -r scripts/requirements.txt
```

### Configure for standalone mode

```bash
cp config.yml.example config.yml
```

Set deployment model:

```yaml
viceroy:
  deployment_model: apple-silicon-standalone
  domain: localhost

infrastructure:
  provider: bare_metal

hardware:
  tier: 1
  gpu:
    vendor: none  # Metal acceleration handled by Ollama natively

gateway:
  models:
    pull_on_setup:
      - llama3.1:8b
      - qwen2.5-coder:7b
```

### Start services via Docker Compose

```bash
cd docker/services-vm
cp .env.example .env
# Edit .env with your values

docker compose up -d
```

### Verify

```bash
# Ollama
curl http://localhost:11434/api/tags

# Open WebUI
curl -f http://localhost:3000/health

# LiteLLM
curl -f http://localhost:4000/health
```

---

## Unified Memory Considerations

Apple Silicon uses unified memory shared between CPU and GPU. Ollama automatically uses Metal for inference, but available memory constrains model sizes:

| Mac RAM | Usable for Models | Recommended Models       |
|---------|-------------------|--------------------------|
| 16 GB   | ~8 GB             | 7B parameter models      |
| 32 GB   | ~18 GB            | 13B–14B parameter models |
| 64 GB   | ~40 GB            | 32B–34B parameter models |
| 96 GB+  | ~60 GB+           | 70B parameter models.    |

Docker Desktop also needs memory. Allocate at least 4 GB to Docker in Docker Desktop settings.

---

## Next Steps

For full Viceroy functionality including sandboxed agent execution and developer workspaces, consider:

- [Apple Silicon Hybrid](apple-silicon-hybrid.md) — Mac for inference, Proxmox for platform
- [Single-Node Deployment](single-node.md) — Full deployment on x86_64 hardware
