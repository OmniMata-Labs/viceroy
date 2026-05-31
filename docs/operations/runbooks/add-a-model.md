# Add a Model

## Purpose

Pull a new model into Ollama and make it available through LiteLLM and Open WebUI.

## When to Use

- You want to use a new LLM that is not currently loaded
- You need a specialized model (coding, reasoning, vision)
- You are upgrading to a newer version of an existing model

## Prerequisites

- Viceroy is deployed and the Gateway layer is running
- SSH access to the Proxmox host
- The model fits within your GPU's VRAM (check [Hardware Tiers](../../hardware/tiers.md))
- Updated `config.yml` with the new model added

---

## Steps

### 1. Check available VRAM

```bash
ssh root@<proxmox-host> "pct exec <ollama-vmid> -- nvidia-smi"
```

Note the available VRAM. Common model sizes:

| Model            | Parameters | VRAM Required |
|------------------|-----------:|--------------:|
| llama3.1:8b      |         8B |         ~5 GB |
| qwen2.5-coder:7b |         7B |         ~4 GB |
| deepseek-r1:14b  |        14B |         ~9 GB |
| llama3.1:70b     |        70B |        ~40 GB |

**Verify:** Available VRAM exceeds the model's requirement.

### 2. Add the model to config.yml

```yaml
gateway:
  models:
    pull_on_setup:
      - llama3.1:8b
      - qwen2.5-coder:7b
      - deepseek-r1:14b       # ← Add new model
```

### 3. Validate configuration

```bash
./setup.sh --validate
```

**Verify:** Validation passes. If it reports a VRAM error, the model is too large for your GPU.

### 4. Pull the model

Option A — Use the model sync script:

```bash
./scripts/model_sync.sh
```

Option B — Pull directly via Ollama API:

```bash
curl -X POST http://<ollama-ip>:11434/api/pull \
  -d '{"name": "deepseek-r1:14b"}'
```

**Verify:** Model appears in the model list:

```bash
curl http://<ollama-ip>:11434/api/tags | jq '.models[].name'
```

### 5. Regenerate LiteLLM config

```bash
./setup.sh --generate
```

This updates `configs/litellm/config.yaml` to include the new model.

### 6. Restart LiteLLM

```bash
ssh ubuntu@<services-vm-ip> "cd /opt/viceroy && docker compose restart litellm"
```

**Verify:** LiteLLM lists the new model:

```bash
curl http://<litellm-ip>:4000/models | jq '.data[].id'
```

### 7. Test inference

```bash
curl -X POST http://<litellm-ip>:4000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-litellm-key>" \
  -d '{
    "model": "deepseek-r1:14b",
    "messages": [{"role": "user", "content": "Hello, what model are you?"}]
  }'
```

**Verify:** Response returns successfully with model output.

---

## After Completion

- [ ] Model appears in Open WebUI model selector
- [ ] Model responds to inference requests via LiteLLM
- [ ] `config.yml` is updated with the new model
- [ ] Commit config changes if using version control

## If Something Goes Wrong

### Model pull fails

Check disk space on the Ollama LXC:

```bash
pct exec <ollama-vmid> -- df -h /
```

Ollama stores models in `~/.ollama/models/`. Ensure sufficient space.

### Model loads but inference fails

Check Ollama logs:

```bash
pct exec <ollama-vmid> -- journalctl -u ollama -n 50
```

Common causes: VRAM exhaustion (too many models loaded simultaneously), corrupted download (re-pull the model).

### LiteLLM does not show the new model

Verify the generated config includes the model:

```bash
grep "deepseek-r1" configs/litellm/config.yaml
```

If missing, re-run `./setup.sh --generate` and restart LiteLLM.
