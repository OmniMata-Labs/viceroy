# Architecture Overview

Viceroy is a self-hosted AI infrastructure platform built on five layers, each responsible for a distinct concern. Every layer is configured through a single `config.yml` file and deployed via a unified bootstrap pipeline.

## Layers

| Layer       | Purpose                        | Core Components                                |
|-------------|--------------------------------|------------------------------------------------|
| **Forge**   | Infrastructure provisioning    | Packer, Terraform, Ansible                     |
| **Gateway** | Model serving and routing      | Ollama, LiteLLM, Open WebUI                    |
| **Agent**   | Autonomous AI execution        | OpenHands, LXC sandboxes, workspace lifecycle  |
| **Studio**  | Developer workspaces           | Coder, code-server, Continue.dev, Aider        |
| **Watch**   | Observability                  | Prometheus, Grafana, Loki                      |

```plaintext
┌─────────────────────────────────────────────────────────┐
│                        Viceroy                          │
├────────────┬────────────┬────────────┬────────────┬─────┤
│   Forge    │  Gateway   │   Agent    │   Studio   │Watch│
│            │            │            │            │     │
│ Packer     │ Ollama     │ OpenHands  │ Coder      │Prom │
│ Terraform  │ LiteLLM    │ Sandboxes  │ code-svr   │Graf │
│ Ansible    │ Open WebUI │ Janitor    │ Continue   │Loki │
└────────────┴────────────┴────────────┴────────────┴─────┘
```

## Infrastructure Model

Viceroy runs on **Proxmox VE** as the hypervisor layer. Workloads are placed in either unprivileged LXC containers or full virtual machines depending on their requirements:

### LXC Containers

Services that need direct hardware access or run as native systemd services use unprivileged LXC containers:

- **Ollama** — GPU workloads via `/dev/nvidia*` device passthrough (never PCIe passthrough)
- **Technitium DNS** — native systemd service
- **Tailscale** — native systemd service
- **MinIO** — native binary or Docker

LXC is preferred over Docker for GPU workloads because device passthrough is simpler and more reliable at the LXC level. See [ADR-002](decisions/ADR-002-lxc-vs-docker-placement.md).

### Virtual Machines

Services that run as Docker containers are grouped into VMs:

- **services-vm** — Runs a Docker Compose stack hosting: Traefik, Authentik, LiteLLM, Open WebUI, Prometheus, Grafana, Loki, n8n, Coder, Gitea, Woodpecker, PostgreSQL
- **agents-vm** — Runs OpenHands with its own Docker daemon, isolated from platform services so that OpenHands's Docker access cannot affect core infrastructure

### Agent Sandboxes

Ephemeral LXC containers created via the Proxmox API on demand. Each sandbox runs a single AI agent task with strict network isolation (default-deny egress). Sandboxes are destroyed on task completion or TTL expiry.

## Config as Single Source of Truth

Every value that differs between deployments lives in `config.yml`. IP addresses, hostnames, domain names, resource allocations, model names, API endpoints — all from config. The only exception is values that cannot be known at config time (e.g., dynamically allocated VMID numbers).

```plaintext
config.yml
    │
    ├──→ validate_config.py     (structural + semantic validation)
    ├──→ generate_configs.py    (produces all downstream configs)
    │       ├── terraform/environments/production.auto.tfvars
    │       ├── ansible/inventory/hosts.yml
    │       ├── ansible/inventory/group_vars/all.yml
    │       └── configs/resolved/*
    │
    ├──→ Terraform              (provisions infrastructure)
    ├──→ Ansible                (configures services)
    └──→ Docker Compose         (runs containerized services)
```

If you find a hardcoded IP address, hostname, or version string in a non-config file, that is a bug.

## Provider Pattern

Storage and database backends use a provider pattern with a decorator-based registry. Business logic interacts only with abstract base classes — never with concrete implementations.

```python
# Correct: Register by decorating the class
@storage_provider("local")
class LocalStorageProvider(StorageProvider):
    ...

# Correct: Factory lookup in config layer
provider_class = get_storage_provider(config["provider"])
provider = provider_class(config)

# Wrong: Importing concrete providers in business logic
from providers.storage.local import LocalStorageProvider  # never in janitor.py
```

Available storage providers: `local`, `s3`
Available database providers: `sqlite`, `postgresql`

New providers are added by creating a module with the `@storage_provider` or `@database_provider` decorator. No changes to business logic required. See [Extending: Storage Providers](../development/extending/storage-providers.md).

## Version Management

All software versions are pinned in `versions.yml`. No version literal appears in any other file. Templates reference versions as variables:

```yaml
# Correct
image: "{{ versions.images.authentik_server }}"

# Wrong
image: "ghcr.io/goauthentik/server:2024.8.3"
```

## Bootstrap Sequence

The bootstrap handles circular dependencies in a specific order:

1. MinIO LXC created via Proxmox API (the only resource created outside Terraform)
2. Terraform initialized with MinIO as S3 backend
3. Terraform manages everything else, including MinIO's configuration
4. Gitea initialized via pre-seeded `app.ini` (no web wizard)
5. Woodpecker OAuth app created via Gitea API
6. Authentik bootstrapped via `AUTHENTIK_BOOTSTRAP_*` environment variables
7. Authentik OIDC applications configured via Terraform authentik provider

## Related Documents

- [Network Architecture](network.md)
- [Service Map](services.md)
- [Security Model](security.md)
- [Architecture Decision Records](decisions/README.md)
