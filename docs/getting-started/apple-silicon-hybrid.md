# Apple Silicon Hybrid

Use an Apple Silicon Mac for local model inference while running the full Viceroy platform on a Proxmox server.

---

## Architecture

```plaintext
┌──────────────────────┐         ┌──────────────────────────────┐
│   Apple Silicon Mac  │         │      Proxmox Server          │
│                      │         │                              │
│   Ollama (Metal)     │◄───────►│   LiteLLM (routes to Mac)    │
│   - llama3.1:8b      │  HTTP   │   Open WebUI                 │
│   - qwen2.5-coder    │         │   Authentik                  │
│                      │         │   Coder                      │
│                      │         │   OpenHands + sandboxes      │
│                      │         │   Grafana, Prometheus, Loki  │
│                      │         │   Gitea, Woodpecker          │
└──────────────────────┘         └──────────────────────────────┘
```

The Mac runs Ollama natively with Metal acceleration. The Proxmox server runs all platform services. LiteLLM routes model requests to the Mac's Ollama instance over the network.

---

## When to Use This

- You have an Apple Silicon Mac with good GPU/RAM and a separate x86_64 server
- The server lacks a discrete GPU (or has a weak one)
- You want the best of both: Apple's unified memory for inference, Proxmox for orchestration

---

## Prerequisites

- Apple Silicon Mac (M1/M2/M3/M4) with 16 GB+ unified memory
- x86_64 server with Proxmox VE 8.1+ (GPU optional)
- Network connectivity between Mac and Proxmox host
- Both machines on the same network or connected via Tailscale

---

## Setup

### On the Mac

Install and start Ollama:

```bash
brew install ollama
ollama serve
```

Pull models:

```bash
ollama pull llama3.1:8b
ollama pull qwen2.5-coder:7b
ollama pull nomic-embed-text
```

Configure Ollama to listen on all interfaces:

```bash
launchctl setenv OLLAMA_HOST "0.0.0.0:11434"
```

Restart Ollama after setting the environment variable.

**Checkpoint:** From the Proxmox server, verify Ollama is reachable:

```bash
curl http://<mac-ip>:11434/api/tags
```

### On the Proxmox server

Follow the [Single-Node Deployment](single-node.md) guide with these config changes:

```yaml
viceroy:
  deployment_model: apple-silicon-hybrid

hardware:
  tier: 1
  gpu:
    vendor: none    # No GPU on the Proxmox server

gateway:
  models:
    pull_on_setup: []  # Models are on the Mac, not pulled on the server
    ollama_api: "http://<mac-ip>:11434"  # Point to Mac's Ollama
```

The key difference: `gateway.models.ollama_api` points to the Mac instead of a local Ollama LXC.

### LiteLLM routing

LiteLLM is configured automatically to route to the Mac's Ollama. The generated LiteLLM config will include:

```yaml
model_list:
  - model_name: llama3.1:8b
    litellm_params:
      model: ollama/llama3.1:8b
      api_base: "http://<mac-ip>:11434"
```

---

## Network Considerations

### Firewall

The Mac must allow incoming connections on port 11434. On macOS, this typically requires allowing Ollama through the firewall in System Settings → Network → Firewall.

### Tailscale

If the Mac and Proxmox server are on different networks, connect both via Tailscale:

```yaml
components:
  remote_access:
    mode: internal
    internal:
      auth_key: { from_env: TAILSCALE_AUTH_KEY }

gateway:
  models:
    ollama_api: "http://100.x.x.x:11434"  # Tailscale IP of the Mac
```

### Latency

Model inference latency is dominated by computation time, not network overhead. For a 7B model generating at ~30 tokens/second, the network adds negligible latency. However, for models that generate large outputs, ensure at least a 1 Gbps connection between the machines.

---

## Failover

If the Mac is unavailable (sleeping, powered off, disconnected):

- LiteLLM returns errors for local model requests
- If `gateway.routing.fallback_chain` includes `commercial`, requests fall back to commercial APIs
- Open WebUI shows a connection error for local models but commercial models continue working

Configure fallback:

```yaml
gateway:
  routing:
    fallback_chain:
      - local        # Try Mac's Ollama first
      - commercial   # Fall back to API providers

  commercial_apis:
    anthropic:
      enabled: true
      api_key: { from_env: ANTHROPIC_API_KEY }
      models:
        - claude-sonnet-4-6
```

---

## Monitoring

The Watch layer monitors the Mac's Ollama endpoint via blackbox exporter HTTP checks. Alerts fire if Ollama becomes unreachable for longer than `watch.alerts.service_down_minutes`.

To add the Mac as a Prometheus node_exporter target, install node_exporter on the Mac:

```bash
brew install node_exporter
brew services start node_exporter
```

And add it to your config (the Prometheus scrape config will include it automatically).

---

## Next Steps

- [Single-Node Deployment](single-node.md) — Full deployment steps
- [Add a Model](../operations/runbooks/add-a-model.md) — Pull additional models on the Mac
