# Hardware Tiers

Viceroy defines hardware tiers to simplify resource allocation. Your tier is set in `config.yml` under `hardware.tier` and determines default resource limits for all services.

---

## Tier Overview

| Tier | GPU | VRAM | Typical Hardware | Estimated Cost |
|------|-----|------|-----------------|----------------|
| **1** | RTX 3090 | 24 GB | Used workstation | $800–1,500 |
| **2** | RTX 4090 | 24 GB | New workstation | $2,000–3,500 |
| **2b** | 2× RTX 3090 | 48 GB | Dual-GPU system | $1,500–3,000 |
| **3** | A100 80GB | 80 GB | Server / Cloud | $5,000–15,000 |

---

## Tier 1 — Starter

**GPU:** NVIDIA RTX 3090 (24 GB VRAM)

Best for personal use and small teams. Runs 7B–14B parameter models comfortably.

### Model Compatibility

| Model | Parameters | VRAM | Fits? | Notes |
|-------|-----------|------|-------|-------|
| llama3.1:8b | 8B | ~5 GB | Yes | Fast, good general purpose |
| qwen2.5-coder:7b | 7B | ~4 GB | Yes | Coding assistant |
| deepseek-r1:14b | 14B | ~9 GB | Yes | Reasoning model |
| mistral:7b | 7B | ~4 GB | Yes | Fast, multilingual |
| nomic-embed-text | — | ~0.3 GB | Yes | Embedding model |
| llama3.1:70b | 70B | ~40 GB | No | Exceeds VRAM |
| qwen2.5-coder:32b | 32B | ~20 GB | Tight | May leave insufficient room for other models |

### Default Resource Allocations

| Service | CPU | RAM | Disk |
|---------|-----|-----|------|
| Ollama LXC | 8 | 16 GB | 100 GB |
| services-vm | 8 | 16 GB | 80 GB |
| agents-vm | 4 | 8 GB | 40 GB |
| DNS LXC | 1 | 512 MB | 4 GB |
| Tailscale LXC | 1 | 256 MB | 2 GB |
| MinIO LXC | 2 | 2 GB | 20 GB |

### Concurrent Models

With 24 GB VRAM, you can typically keep 1–2 models loaded simultaneously. Ollama automatically loads/unloads models based on requests. The most recently used model stays in VRAM.

---

## Tier 2 — Enthusiast

**GPU:** NVIDIA RTX 4090 (24 GB VRAM)

Same VRAM as Tier 1, but significantly faster inference due to the 4090's higher memory bandwidth and newer architecture. Same model compatibility as Tier 1.

### Performance Improvement over Tier 1

| Model | Tier 1 (3090) | Tier 2 (4090) | Speedup |
|-------|--------------|--------------|---------|
| llama3.1:8b | ~25 tok/s | ~40 tok/s | ~1.6× |
| deepseek-r1:14b | ~15 tok/s | ~25 tok/s | ~1.7× |

### Default Resource Allocations

| Service | CPU | RAM | Disk |
|---------|-----|-----|------|
| Ollama LXC | 8 | 16 GB | 100 GB |
| services-vm | 12 | 24 GB | 100 GB |
| agents-vm | 6 | 12 GB | 60 GB |

---

## Tier 2b — Dual GPU

**GPU:** 2× NVIDIA RTX 3090 (48 GB VRAM total)

Doubles the available VRAM, allowing 32B–34B parameter models and multiple concurrent smaller models.

### Additional Model Compatibility

| Model | Parameters | VRAM | Fits? |
|-------|-----------|------|-------|
| qwen2.5-coder:32b | 32B | ~20 GB | Yes |
| deepseek-r1:32b | 32B | ~20 GB | Yes |
| llama3.1:70b (Q4) | 70B | ~40 GB | Yes (quantized) |

### GPU Passthrough

Both GPUs are passed through to the Ollama LXC. Configure in `config.yml`:

```yaml
hardware:
  tier: 2b
  gpu:
    vram_gb: 48
    devices:
      - /dev/nvidia0
      - /dev/nvidia1
      - /dev/nvidiactl
      - /dev/nvidia-uvm
      - /dev/nvidia-uvm-tools
```

---

## Tier 3 — Professional / Data Center

**GPU:** NVIDIA A100 80GB (or equivalent: H100, L40S)

Enterprise-grade hardware for large models and high-throughput inference.

### Model Compatibility

| Model | Parameters | VRAM | Fits? |
|-------|-----------|------|-------|
| llama3.1:70b | 70B | ~40 GB | Yes |
| qwen2.5-coder:32b | 32B | ~20 GB | Yes |
| deepseek-r1:70b | 70B | ~40 GB | Yes |
| mixtral:8x7b | 46B | ~26 GB | Yes |
| llama3.1:70b + 8b | 70B + 8B | ~45 GB | Yes (concurrent) |

### Default Resource Allocations

| Service | CPU | RAM | Disk |
|---------|-----|-----|------|
| Ollama LXC | 16 | 32 GB | 200 GB |
| services-vm | 16 | 32 GB | 200 GB |
| agents-vm | 8 | 16 GB | 100 GB |

---

## Choosing a Tier

### Decision Factors

| Factor | Recommendation |
|--------|---------------|
| Personal / learning | Tier 1 |
| Personal with speed | Tier 2 |
| Small team (2–5) | Tier 2 or 2b |
| Larger team (5+) | Tier 3 |
| Large model requirements (70B+) | Tier 2b or 3 |
| Budget-constrained | Tier 1 (used 3090) |

### CPU-Only Mode

No GPU tier is needed if you exclusively use commercial APIs:

```yaml
hardware:
  tier: 1
  gpu:
    vendor: none
    vram_gb: 0

gateway:
  models:
    pull_on_setup: []
  routing:
    fallback_chain:
      - commercial
```

This runs the full platform without local model serving. All inference is routed to configured commercial API providers.

---

## VRAM Estimation

To estimate VRAM requirements for a model:

- **Full precision (FP16):** Parameters × 2 bytes. A 7B model needs ~14 GB.
- **4-bit quantized (Q4):** Parameters × 0.5 bytes + overhead. A 7B model needs ~4 GB.
- **Ollama default (Q4_0):** Most Ollama models use 4-bit quantization by default.

Ollama needs additional VRAM overhead (~500 MB) for the runtime context.

Formula: `VRAM needed ≈ (Parameters × 0.5 GB) + 1 GB overhead`

| Parameters | Estimated VRAM (Q4) |
|-----------|-------------------|
| 7B | ~4.5 GB |
| 8B | ~5 GB |
| 14B | ~8 GB |
| 32B | ~17 GB |
| 70B | ~36 GB |

---

## Next Steps

- [Hardware Requirements](requirements.md) — Detailed requirements by component
- [Prerequisites](../getting-started/prerequisites.md) — Software requirements
