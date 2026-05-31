# Service Map

All services deployed by Viceroy, their placement, ports, and dependencies.

## Placement Overview

```plaintext
┌─────────────────────────────────────────────────────────────────────┐
│  Proxmox Host (pve01)                                               │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
│  │  Ollama LXC  │  │   DNS LXC    │  │ Tailscale LXC│               │
│  │  GPU device  │  │  Technitium  │  │   systemd    │               │
│  │  passthrough │  │    systemd   │  │   native     │               │
│  │  :11434      │  │   :53,:5380  │  │              │               │
│  └──────────────┘  └──────────────┘  └──────────────┘               │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐                                 │
│  │  MinIO LXC   │  │   PBS LXC    │                                 │
│  │  :9000,:9001 │  │   :8007      │                                 │
│  └──────────────┘  └──────────────┘                                 │
│                                                                     │
│  ┌──────────────────────────────────────────────────────┐           │
│  │  services-vm (Docker Compose)                        │           │
│  │                                                      │           │
│  │  Traefik ─── Authentik ─── PostgreSQL ─── Redis      │           │
│  │  LiteLLM ─── Open WebUI ─── Coder                    │           │
│  │  Gitea ──── Woodpecker ─── n8n                       │           │
│  │  Prometheus ── Grafana ── Loki ── Promtail           │           │
│  │  Blackbox Exporter ── Pushgateway                    │           │
│  └──────────────────────────────────────────────────────┘           │
│                                                                     │
│  ┌──────────────────────────────────────────────────────┐           │
│  │  agents-vm (Docker Compose)                          │           │
│  │                                                      │           │
│  │  OpenHands ─── Workspace Manager API                 │           │
│  └──────────────────────────────────────────────────────┘           │
│                                                                     │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                             │
│  │ Sandbox  │ │ Sandbox  │ │ Sandbox  │  (ephemeral LXCs)           │
│  │ LXC 1    │ │ LXC 2    │ │ LXC N    │                             │
│  └──────────┘ └──────────┘ └──────────┘                             │
└─────────────────────────────────────────────────────────────────────┘
```

## Service Details

### Infrastructure Services (Management VLAN)

| Service    | Container  | Port(s)      | Protocol | Dependencies | Notes                                |
|------------|------------|--------------|----------|--------------|--------------------------------------|
| MinIO      | LXC        | 9000, 9001   | HTTP     | —            | Terraform state, workspace archives  |
| PBS        | LXC        | 8007         | HTTPS    | —            | Proxmox Backup Server                |
| DNS        | LXC        | 53, 5380     | DNS/HTTP | —            | Technitium DNS Server                |
| Tailscale  | LXC        | —            | WireGuard| —            | Subnet router for remote access      |

### Platform Services (services-vm)

| Service            | Container | Port(s)  | Protocol | Dependencies                        |
|--------------------|-----------|----------|----------|-------------------------------------|
| PostgreSQL         | Docker    | 5432     | TCP      | —                                   |
| Redis              | Docker    | 6379     | TCP      | —                                   |
| Traefik            | Docker    | 80, 443  | HTTP/S   | —                                   |
| Authentik Server   | Docker    | 9000     | HTTP     | PostgreSQL, Redis                   |
| Authentik Worker   | Docker    | —        | —        | PostgreSQL, Redis                   |
| Gitea              | Docker    | 3000     | HTTP     | PostgreSQL                          |
| Woodpecker Server  | Docker    | 8000     | HTTP     | PostgreSQL, Gitea (OAuth)           |
| Woodpecker Agent   | Docker    | —        | gRPC     | Woodpecker Server                   |
| n8n                | Docker    | 5678     | HTTP     | PostgreSQL                          |

### Gateway Services

| Service    | Container    | Port(s) | Protocol | Dependencies        |
|------------|--------------|---------|----------|---------------------|
| Ollama     | LXC (GPU)    | 11434   | HTTP     | NVIDIA drivers      |
| LiteLLM    | Docker (svc) | 4000    | HTTP     | PostgreSQL, Ollama  |
| Open WebUI | Docker (svc) | 8080    | HTTP     | LiteLLM (or Ollama) |

### Agent Services

| Service            | Container    | Port(s) | Protocol | Dependencies           |
|--------------------|--------------|---------|----------|------------------------|
| OpenHands          | Docker (agt) | 3000    | HTTP     | Docker daemon, LiteLLM |
| Workspace Manager  | Docker (agt) | 8000    | HTTP     | Storage providers      |

### Studio Services

| Service | Container   | Port(s) | Protocol | Dependencies            |
|---------|-------------|---------|----------|-------------------------|
| Coder   | Docker (svc)| 7080    | HTTP     | PostgreSQL, Proxmox API |

### Watch Services

| Service            | Container    | Port(s) | Protocol | Dependencies     |
|--------------------|--------------|---------|----------|------------------|
| Prometheus         | Docker (svc) | 9090    | HTTP     | —                |
| Grafana            | Docker (svc) | 3000    | HTTP     | Prometheus, Loki |
| Loki               | Docker (svc) | 3100    | HTTP     | MinIO (optional) |
| Promtail           | Docker (svc) | 9080    | HTTP     | Loki             |
| Blackbox Exporter  | Docker (svc) | 9115    | HTTP     | —                |
| Pushgateway        | Docker (svc) | 9091    | HTTP     | —                |
| Node Exporter      | native       | 9100    | HTTP     | —                |

## Dependency Graph

```plaintext
PostgreSQL ◄── Authentik
           ◄── Gitea ◄── Woodpecker
           ◄── LiteLLM
           ◄── n8n
           ◄── Coder

Redis ◄── Authentik

Ollama ◄── LiteLLM ◄── Open WebUI
                    ◄── OpenHands
                    ◄── Continue.dev (in workspaces)
                    ◄── Aider (in workspaces)

Authentik ◄── Traefik (forward auth)
          ◄── All user-facing services (OIDC)

Prometheus ◄── Grafana
Loki ◄── Grafana
Promtail ──► Loki

MinIO ◄── Terraform (state backend)
      ◄── Workspace Manager (S3 storage tier)
      ◄── Loki (log chunk storage, optional)
```

## Docker Compose Stacks

### services-vm (`docker/services-vm/compose.yml`)

All platform, gateway (except Ollama), studio, and watch services. Shared PostgreSQL and Redis instances. All services pinned to exact versions from `versions.yml`.

### agents-vm (`docker/agents-vm/compose.yml`)

OpenHands and the Workspace Manager API. Separated from services-vm so that OpenHands's Docker socket access cannot affect platform services. See [ADR-002](decisions/ADR-002-lxc-vs-docker-placement.md).

### netboot (`docker/netboot/compose.yml`)

Optional. dnsmasq (DHCP/PXE), nginx (HTTP file server), and the provision callback API. Only deployed when `netboot.enabled: true`.

## External Mode

When a component is set to `mode: external`, Viceroy does not deploy it but configures all dependent services to connect to your existing instance. For example, setting `components.auth.mode: external` skips Authentik deployment but configures every service with external OIDC credentials from your provider.
