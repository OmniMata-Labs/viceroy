# Network Architecture

Viceroy uses three isolated VLANs to separate management traffic, application services, and agent sandboxes. All network configuration is defined in the `network` section of `config.yml`.

## VLAN Topology

```plaintext
┌──────────────────────────────────────────────────────────────────┐
│                        Physical Network                          │
├──────────────────┬──────────────────┬────────────────────────────┤
│   Management     │    Services      │         Agents             │
│   vmbr0          │    vmbr1         │         vmbr2              │
│   10.0.0.0/24    │    10.0.1.0/24   │         10.0.2.0/24        │
│                  │                  │                            │
│  Proxmox hosts   │  services-vm     │  Ephemeral sandboxes       │
│  MinIO           │  agents-vm       │  Default-deny egress       │
│  PBS             │  Ollama LXC      │  No route to mgmt/svc      │
│  DNS (Technitium)│  All apps via    │                            │
│  Tailscale       │  Docker Compose  │                            │
└──────────────────┴──────────────────┴────────────────────────────┘
```

### Management VLAN (`10.0.0.0/24` — `vmbr0`)

Infrastructure services that should not be directly accessible to users:

| Service         | Default IP   | Purpose                                              |
|-----------------|--------------|------------------------------------------------------|
| Proxmox host(s) | `10.0.0.1+`  | Hypervisor management                                |
| DNS             | `10.0.0.3`   | Internal DNS resolution                              |
| Tailscale       | `10.0.0.4`   | VPN / remote access gateway                          |
| PBS             | `10.0.0.5`   | Proxmox Backup Server                                |
| MinIO           | `10.0.0.20`  | Object storage (Terraform state, workspace archives) |

### Services VLAN (`10.0.1.0/24` — `vmbr1`)

All application services. HTTP traffic is fronted by Traefik:

| Service      | Default IP   | Hostname             | Purpose                  |
|--------------|--------------|----------------------|--------------------------|
| services-vm  | `10.0.1.5`   | —                    | Docker Compose host      |
| agents-vm    | `10.0.1.6`   | —                    | OpenHands Docker host    |
| Ollama       | `10.0.1.10`  | `ollama.<domain>`    | Model serving            |
| LiteLLM      | `10.0.1.11`  | `gateway.<domain>`   | Model routing proxy      |
| Open WebUI   | `10.0.1.12`  | `chat.<domain>`      | Chat interface           |
| Coder        | `10.0.1.21`  | `studio.<domain>`    | Dev workspaces           |
| OpenHands    | `10.0.1.6`   | `agent.<domain>`     | AI agent                 |

### Agents VLAN (`10.0.2.0/24` — `vmbr2`)

Ephemeral sandbox containers. This VLAN is **isolated by default**:

- **Default-deny egress** — sandboxes cannot reach the internet
- **No route to management or services** — sandboxes cannot interact with platform infrastructure
- Network access is granted per-sandbox via nftables rules based on the sandbox profile

## Reverse Proxy (Traefik)

All HTTP services are accessed through Traefik running on the services-vm. Traefik handles:

- **TLS termination** — certificates via Let's Encrypt DNS-01 challenge (no open ports required)
- **Host-based routing** — each service gets `<hostname>.<domain>` (e.g., `chat.ai.local`)
- **Forward authentication** — requests are authenticated via Authentik before reaching backend services
- **Dynamic configuration** — routing rules generated from `config.yml` by `generate_configs.py`

```plaintext
Internet/Tailscale
       │
       ▼
   Traefik (:443)
       │
       ├── chat.ai.local    → Authentik → Open WebUI
       ├── gateway.ai.local → Authentik → LiteLLM
       ├── studio.ai.local  → Authentik → Coder
       ├── agent.ai.local   → Authentik → OpenHands
       ├── watch.ai.local   → Authentik → Grafana
       ├── code.ai.local    → Authentik → Gitea
       ├── ci.ai.local      → Authentik → Woodpecker
       ├── automate.ai.local→ Authentik → n8n
       └── auth.ai.local    → Authentik (login portal)
```

Services marked `internal_only: true` in config (Ollama, Prometheus, Traefik, DNS, etc.) are not exposed through Traefik and are only accessible on the internal network.

### External Reverse Proxy

When `components.reverse_proxy.mode: external`, Viceroy generates configuration snippets for your existing proxy (nginx, HAProxy, Caddy, Apache, or F5) and writes them to the configured `config_output_path`. You are responsible for including these snippets in your proxy configuration.

## Remote Access (Tailscale)

Tailscale provides secure remote access without opening firewall ports:

- Runs as a native systemd service in an unprivileged LXC on the management VLAN
- Advertises all three network CIDRs as subnet routes (configurable via `advertise_routes`)
- MagicDNS can optionally resolve `<hostname>.<domain>` names
- Authentication tied to your Tailscale account (or Headscale for self-hosted control plane)

When `components.remote_access.mode: external`, Viceroy does not deploy Tailscale. All services bind to their configured internal IPs and routing via your existing VPN is your responsibility.

## DNS (Technitium)

Internal DNS resolution for all Viceroy services:

- Runs in an unprivileged LXC on the management VLAN
- Creates DNS records for every service defined in `config.yml`
- Forwards unknown queries to upstream resolvers (default: `1.1.1.1`, `9.9.9.9`)
- When `components.dns.mode: external`, Viceroy does not deploy Technitium and relies on your existing DNS infrastructure

## Firewall Rules

### Host-Level (UFW)

Every Proxmox host and LXC runs UFW with a default-deny-incoming policy:

- SSH allowed from management CIDR only
- Service-specific ports opened per role (e.g., Ollama allows `:11434` from services CIDR)
- Proxmox web UI (`:8006`) allowed from management CIDR only

### Sandbox Isolation (nftables)

Each agent sandbox gets per-container nftables rules applied via `pct exec` at provisioning time:

```plaintext
# Default policy
nft add rule ip filter OUTPUT drop

# Profile-specific exceptions (e.g., "coding" profile)
nft add rule ip filter OUTPUT ip daddr {pypi.org, npmjs.com} tcp dport 443 accept
```

Sandbox network policy is defined in `agent.sandbox.profiles` and applied by `sandbox_create.py`.

### Inter-VLAN Routing

- Management → Services: **allowed** (management can reach all services)
- Services → Management: **restricted** (only specific service-to-service paths, e.g., LiteLLM → Ollama)
- Agents → anything: **denied by default** (per-sandbox exceptions via nftables)
- Services/Management → Agents: **allowed** (for provisioning and monitoring)

## Port Reference

See [Service Ports Reference](../operations/reference/service-ports.md) for the complete list of ports used by each service.
