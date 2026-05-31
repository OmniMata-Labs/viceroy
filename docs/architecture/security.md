# Security Model

Viceroy implements defense-in-depth across secrets management, authentication, network isolation, and host hardening.

## Secrets Management (SOPS + age)

All secrets are encrypted at rest using [SOPS](https://github.com/getsops/sops) with [age](https://github.com/FiloSottile/age) encryption.

### Principles

- **No secrets in git** — `secrets/*.env` files are `.gitignored`. Only encrypted (`*.enc.env`) files are committed.
- **No secrets in config** — `config.yml` uses `{ from_env: VAR_NAME }` placeholders. Values are resolved at runtime from environment variables.
- **No hardcoded credentials** — API keys, passwords, and tokens are injected via SOPS-encrypted environment files.

### Workflow

```bash
# Generate an age keypair (one-time setup)
age-keygen -o ~/.config/sops/age/keys.txt

# Encrypt secrets
sops --encrypt --age <public-key> secrets/all.env > secrets/all.enc.env

# Decrypt and run commands with secrets in environment
sops exec-env secrets/all.enc.env 'viceroy bootstrap'
```

The `.sops.yaml` file at the repository root defines which age public key encrypts each secrets file. See [Secrets Setup](../getting-started/secrets-setup.md) and [ADR-005](decisions/ADR-005-sops-age-secrets.md).

### Alternative Secrets Backends

Viceroy also supports:

- **HashiCorp Vault** — for teams with existing Vault infrastructure
- **AWS Secrets Manager** — for AWS-based deployments
- **Azure Key Vault** — for Azure-based deployments
- **GCP Secret Manager** — for GCP-based deployments

Configure via `components.secrets.mode` in `config.yml`.

## Authentication (Authentik SSO)

All user-facing services are protected by [Authentik](https://goauthentik.io/), an open-source identity provider:

### OIDC Integration

Every user-facing service is registered as an OIDC application in Authentik via the Terraform authentik provider:

- Open WebUI, Grafana, Coder, n8n, Gitea, Woodpecker, LiteLLM dashboard

### Traefik Forward Auth

HTTP requests pass through Traefik's forward authentication middleware before reaching backend services:

```plaintext
User Request → Traefik → Authentik (verify session) → Backend Service
                              │
                              └── Redirect to login if unauthenticated
```

### Bootstrap

Authentik is initialized without manual interaction:

1. Admin credentials set via `AUTHENTIK_BOOTSTRAP_*` environment variables
2. OIDC applications configured via Terraform after Authentik is healthy
3. No web wizard — fully automated first-run setup

### External Authentication

When `components.auth.mode: external`, Viceroy does not deploy Authentik. All services are configured with OIDC credentials from your existing identity provider (Azure AD, Okta, Google Workspace, Keycloak, etc.).

## Sandbox Isolation

Agent sandboxes are the highest-risk workload — they execute arbitrary AI-generated code. Isolation is enforced at multiple levels:

### Container Isolation (LXC)

- **Unprivileged LXC containers** — sandboxes run as unprivileged LXC, mapping container root to a high-UID range on the host
- **Dedicated VLAN** — sandboxes are on the agents VLAN (`10.0.2.0/24`), which has no route to management or services VLANs
- **Ephemeral** — each sandbox is created for a single task and destroyed on completion or TTL expiry
- **Resource limits** — CPU, memory, and disk are capped per-sandbox via config

### Network Isolation (nftables)

Per-container firewall rules applied at provisioning time:

```plaintext
Default policy: DROP all egress

Profile "default":    No network access
Profile "coding":     Allow pypi.org, npmjs.com, crates.io, pkg.go.dev, github.com on :443
Profile "research":   Allow all egress
```

Sandbox profiles are defined in `agent.sandbox.profiles` in `config.yml`. Network rules are applied by `sandbox_create.py` via `pct exec`.

### Filesystem Isolation

- Sandboxes get bind-mounted input and output directories only
- No access to host filesystem outside designated mount points
- Output size is capped at `agent.sandbox.max_output_gb`

### Lifecycle Enforcement

- **TTL** — hard cap at `agent.sandbox.max_ttl_minutes` (default: 8 hours)
- **Watchdog** — `sandbox_watchdog.py` runs every 60 seconds via systemd timer, destroying expired sandboxes
- **Cleanup** — outputs extracted and stored; LXC container fully destroyed after task completion

## Host Hardening

The `common` Ansible role applies baseline hardening to all hosts and containers:

### SSH

- Password authentication disabled
- Root login restricted to specific IPs only
- Public key authentication required
- Key deployed from `forge.ansible.private_key_file`

### Firewall (UFW)

- Default deny incoming on all hosts
- Service-specific ports opened per role
- Proxmox web UI (`:8006`) restricted to management CIDR
- SSH restricted to management CIDR

### System

- NTP via chrony (time synchronization is critical for TLS and logging)
- Unattended upgrades disabled (Viceroy manages updates explicitly via Woodpecker pipelines)
- Dedicated `viceroy` system user for service operations

## Docker Security

- All images pinned to exact versions from `versions.yml` — never `:latest`
- Resource limits (`mem_limit`, `cpus`) on every container
- Log rotation configured (10MB max, 3 files)
- Docker socket mounted only where required (agents-vm for OpenHands)
- agents-vm separated from services-vm specifically to isolate Docker socket access

## Secrets Inventory

Required secrets (defined in `secrets/all.enc.env.example`):

| Variable                    | Used By                        |
|-----------------------------|--------------------------------|
| `AUTHENTIK_ADMIN_EMAIL`     | Authentik bootstrap            |
| `AUTHENTIK_ADMIN_PASSWORD`  | Authentik bootstrap            |
| `AUTHENTIK_BOOTSTRAP_TOKEN` | Authentik API access           |
| `ACME_EMAIL`                | Let's Encrypt certificates     |
| `TAILSCALE_AUTH_KEY`        | Tailscale node registration    |
| `MINIO_ACCESS_KEY`          | MinIO / S3 storage access      |
| `MINIO_SECRET_KEY`          | MinIO / S3 storage access      |
| `ANTHROPIC_API_KEY`         | Commercial API (optional)      |
| `OPENAI_API_KEY`            | Commercial API (optional)      |

See `secrets/README.md` for the complete list and setup instructions.

## Update Security

- Renovate monitors Docker image versions with `automerge: false` and a 3-day stability period for critical services
- Security patches applied automatically on a weekly schedule via Woodpecker (`0 2 * * 0`)
- All updates go through the deploy pipeline: snapshot → update → healthcheck → rollback on failure
