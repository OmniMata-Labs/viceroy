# CLAUDE.md — Viceroy Bootstrap Instructions

This file is the operating procedure for an AI agent bootstrapping the Viceroy
project from an empty repository to a complete, production-ready codebase.

Read this file completely before creating a single file or writing a single line
of code. Every decision made during implementation must be consistent with the
specifications here.

---

## What You Are Doing

You are implementing **Viceroy** — a source-available, self-hosted AI
infrastructure platform. The full architecture is documented across this
repository. Your job is to make it real: every file you create must be
complete, correct, and ready to run on real hardware without modification
beyond what a user configures in `config.yml`.

This is not a prototype. It is not a proof of concept. Every script must
handle errors. Every role must be idempotent. Every Terraform module must
have complete variable definitions. Every Docker image must be pinned.
Every secret must be injected via environment variable. If something is
complex, implement it correctly — do not stub it.

---

## Primary Reference Documents

Before implementing any component, read these files:

1. **`config.yml.example`** — The canonical specification of every
   configurable aspect of the system. If it appears in config.yml.example,
   it must be implemented. If it is not in config.yml.example, it should
   not be hardcoded anywhere.

2. **`versions.yml`** — All software versions. Never hardcode a version
   number anywhere except versions.yml. Every Docker image, Terraform
   provider, Ansible collection, and native binary version lives here.

3. **`docs/architecture/decisions/`** — Architecture Decision Records
   explaining why key decisions were made. Follow them.

---

## How To Work

### Phase-based execution

Work in phases. Complete each phase fully before starting the next. At the
end of each phase, verify internal consistency before committing. Run the
validation command specified for that phase. Do not proceed until it passes.

### Read before writing

Before creating any file, read all existing files that it will interact
with. Check for naming conventions, import patterns, and configuration
structures already established. Consistency matters more than cleverness.

### Check for existing content

The repository may already contain files from prior phases. Before creating
a file, check whether it exists. Before adding an import, check whether it
is already imported. Before defining a class, check whether it is already
defined.

### Commit after each phase

Each phase ends with a git commit. The commit message follows the format:
`feat(phase-N): <description>`. This creates checkpoints for rollback and
makes the bootstrap resumable if interrupted.

---

## Quality Standards — Non-Negotiable

These apply to every file you create, without exception.

### Shell scripts
- First line after shebang: `set -euo pipefail`
- Every function documented with a comment
- Meaningful exit codes (0 = success, 1 = error, 2 = missing prerequisite)
- Error messages to stderr: `echo "ERROR: message" >&2`
- No `cd` without a corresponding `pushd`/`popd` or subshell
- Quote all variable expansions: `"${VAR}"` not `$VAR`

### Python files
- Type hints on all function signatures and class attributes
- Docstrings on all public functions and classes
- No bare `except:` — always catch specific exceptions
- No `print()` in library code — use `logging`
- All paths as `pathlib.Path`, never string concatenation
- f-strings for string formatting, not `.format()` or `%`
- Required imports at the top, optional imports inside functions with
  clear `ImportError` messages explaining what to install

### Terraform modules
- `variables.tf`: every variable has `type`, `description`, and either
  `default` or is marked as required
- `outputs.tf`: every output has `description`
- `versions.tf`: required_providers with exact version constraints
- `main.tf`: resources grouped logically with comments
- No hardcoded values — everything from variables
- Every resource has a meaningful `description` or tag

### Ansible roles
- `defaults/main.yml`: all role variables with comments and defaults
- `tasks/main.yml`: every task has a `name` that describes what it does
- Every task that changes state has appropriate `changed_when` condition
- Service restarts via handlers, not direct `systemd` tasks
- Idempotent: running the role twice on a correctly configured system
  must produce zero changes
- No `shell:` or `command:` tasks where an Ansible module exists

### Docker Compose files
- Every image pinned to exact version from versions.yml (never `:latest`)
- Every service has: `restart: unless-stopped`, `healthcheck`,
  `logging` configuration, `mem_limit`, and `cpus`
- Environment variables sourced from `.env` files, never hardcoded
- Named volumes for all persistent data
- Networks explicitly defined and assigned

### Configuration templates (Jinja2)
- Every template variable must exist in the Ansible role's defaults
- Templates generate syntactically valid output for all valid inputs
- Comments in generated files say "Generated by Viceroy — do not edit directly"

### Generated files
- First line: `# Generated by Viceroy from config.yml — do not edit directly`
- Second line: `# Regenerate with: viceroy generate`

---

## Architecture Constraints — Must Follow

### LXC vs VM placement
```
Ollama             → Unprivileged LXC with GPU device passthrough
                     /dev/nvidia* mapped in, never PCIe passthrough
DNS (Technitium)   → Unprivileged LXC, native systemd service
Tailscale          → Unprivileged LXC, native systemd service
MinIO              → Unprivileged LXC, native binary or Docker
services-vm        → Full VM running Docker Compose
                     Hosts: Traefik, Authentik, LiteLLM, Open WebUI,
                            Prometheus, Grafana, Loki, n8n, Coder,
                            Gitea, Woodpecker, PostgreSQL
agents-vm          → Full VM with its own Docker daemon
                     Hosts: OpenHands
                     Separate from services-vm so OpenHands's Docker
                     daemon cannot affect platform services
Agent sandboxes    → LXCs created via Proxmox API on demand
                     Destroyed on task completion or TTL expiry
```

Never reverse these decisions. An agent asking "why can't I run Ollama
in Docker on the services VM?" has a clear answer: GPU device passthrough
is simpler for LXC, and model serving should be isolated from platform
services.

### Config as the single source of truth
Every value that differs between deployments must come from config.yml.
IP addresses, hostnames, domain names, resource allocations, model names,
API endpoints — all from config. The only exception is values that cannot
be known at config time (e.g. dynamically allocated VMID numbers).

Check: if you find yourself writing `10.0.1.10` in a non-config file,
that is wrong. It should be a template variable, a Terraform variable
reference, or an Ansible variable.

### Provider pattern (storage and database)
```python
# CORRECT: Register by decorating the class
@storage_provider("local")
class LocalStorageProvider(StorageProvider):
    ...

# WRONG: Importing concrete providers in business logic
from providers.storage.local import LocalStorageProvider  # never in janitor.py
```

The janitor, manager, and all orchestration code interact only with the
`StorageProvider` ABC and `WorkspaceRepository` ABC. Concrete provider
classes are only referenced in `config.py` (the factory layer) and in
their own modules.

### Versions from versions.yml only
```python
# CORRECT
image: "{{ versions.images.authentik_server }}"

# WRONG
image: "ghcr.io/goauthentik/server:2024.8.3"
```

The only file allowed to contain version literals is `versions.yml`.
Everywhere else, versions are template variables referencing versions.yml.

### Secrets via environment variables
```yaml
# CORRECT
password: "{{ lookup('env', 'AUTHENTIK_ADMIN_PASSWORD') }}"
api_key:  { from_env: ANTHROPIC_API_KEY }

# WRONG
password: "changeme123"
api_key:  "sk-ant-..."
```

No secret, credential, API key, or password appears literally in any
committed file. The secrets/ directory contains SOPS-encrypted files.
Scripts that need secrets call `sops exec-env secrets/all.enc.env <cmd>`.

### Idempotency
Every Ansible role, every bootstrap phase, every script must be safe to
run multiple times on the same system. A fresh run and a re-run on an
already-configured system must produce the same end state. Re-runs on a
correctly configured system must make zero changes.

### Bootstrap sequence for circular dependencies
```
1. MinIO LXC created via Proxmox API (manual/scripted outside Terraform)
   → This is the ONLY thing created outside Terraform
2. Terraform initialized with MinIO as S3 backend
3. Terraform manages everything else, including MinIO's configuration
4. Gitea initialized via pre-seeded app.ini (no web wizard)
5. Woodpecker OAuth app created via Gitea API
6. Authentik bootstrapped via AUTHENTIK_BOOTSTRAP_* environment variables
7. Authentik OIDC applications configured via Terraform authentik provider
```

---

## Layer Architecture Reference

```
Viceroy
├── Forge      Infrastructure provisioning (Packer → Terraform → Ansible)
├── Gateway    Model serving and routing (Ollama + LiteLLM + Open WebUI)
├── Agent      Autonomous AI execution (OpenHands + sandboxes + workspace lifecycle)
├── Studio     Developer workspaces (Coder + code-server + Continue.dev)
└── Watch      Observability (Prometheus + Grafana + Loki)
```

Config keys, CLI subcommands, documentation sections, and Ansible tags
all follow this naming. Do not invent alternative names for these layers.

---

## Complete File Tree

Create every file in this tree. Files marked `[G]` are generated from
config.yml at deploy time — create the template and generator, not the
output. Files marked `[E]` are example/template files users copy and fill.

```
viceroy/
│
├── CLAUDE.md                         [this file]
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE                           [source available license]
├── COMMERCIAL_LICENSE
├── NOTICE
├── .gitignore
├── .gitattributes
├── .sops.yaml                        [E] - references user's age public key
├── renovate.json
│
├── versions.yml                      canonical version pins
├── config.yml.example               [E] canonical config reference
│
├── scripts/
│   ├── providers/
│   │   ├── __init__.py
│   │   ├── registry.py
│   │   ├── storage/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── local.py
│   │   │   └── s3.py
│   │   └── database/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── sql_base.py
│   │       ├── sqlite.py
│   │       └── postgresql.py
│   ├── models.py
│   ├── config_loader.py
│   ├── config.py
│   ├── validate_config.py
│   ├── generate_configs.py
│   ├── workspace_janitor.py
│   ├── workspace_manager.py
│   ├── gitea_init.py
│   ├── verify_woodpecker.py
│   ├── sandbox_create.py
│   ├── sandbox_destroy.py
│   ├── sandbox_watchdog.py
│   ├── model_sync.sh
│   ├── smoke_tests.sh
│   ├── restore_snapshot.py
│   ├── requirements.txt
│   └── netboot/
│       ├── prepare_installer.py
│       ├── bmc_power.py
│       ├── wait_for_nodes.py
│       ├── generate_answer_files.py
│       └── provision_api/
│           ├── app.py
│           ├── models.py
│           └── requirements.txt
│
├── setup.sh                          main entry point
│
├── packer/
│   ├── plugins.pkr.hcl
│   ├── variables.pkr.hcl
│   └── builds/
│       ├── base/
│       │   ├── base.pkr.hcl
│       │   ├── http/
│       │   │   └── user-data         cloud-init autoinstall
│       │   └── scripts/
│       │       ├── 00-update.sh
│       │       ├── 01-packages.sh
│       │       └── 02-hardening.sh
│       ├── gpu/
│       │   ├── gpu.pkr.hcl
│       │   └── scripts/
│       │       └── 00-nvidia.sh
│       ├── service/
│       │   ├── service.pkr.hcl
│       │   └── scripts/
│       │       └── 00-docker.sh
│       └── workspace/
│           ├── workspace.pkr.hcl
│           └── scripts/
│               ├── 00-code-server.sh
│               └── 01-dev-tools.sh
│
├── terraform/
│   ├── backend.tf                    S3 backend pointing at MinIO
│   ├── modules/
│   │   ├── proxmox-lxc/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   ├── outputs.tf
│   │   │   └── versions.tf
│   │   ├── proxmox-vm/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   ├── outputs.tf
│   │   │   └── versions.tf
│   │   ├── proxmox-network/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── versions.tf
│   │   └── sandbox-pool/
│   │       ├── main.tf
│   │       ├── variables.tf
│   │       └── versions.tf
│   ├── cluster/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── nodes.tf
│   │   ├── network.tf
│   │   └── storage.tf
│   ├── services/
│   │   ├── foundation.tf             DNS, Tailscale LXCs
│   │   ├── ai-core.tf                Ollama LXC, services VM, agents VM
│   │   ├── observability.tf
│   │   └── platform.tf               MinIO, PBS
│   ├── authentik/
│   │   ├── main.tf                   all OIDC application definitions
│   │   ├── variables.tf
│   │   └── versions.tf
│   ├── coder/
│   │   └── templates/
│   │       ├── ai-dev/
│   │       │   ├── main.tf
│   │       │   ├── variables.tf
│   │       │   ├── cloud-init.yml.tpl
│   │       │   └── scripts/
│   │       │       └── startup.sh
│   │       └── quick-task/
│   │           ├── main.tf
│   │           └── variables.tf
│   └── environments/
│       ├── single-node.tfvars.example   [E]
│       └── multi-node.tfvars.example    [E]
│
├── ansible/
│   ├── ansible.cfg
│   ├── inventory/
│   │   ├── hosts.yml.example         [E]
│   │   └── group_vars/
│   │       ├── all.yml.example       [E]
│   │       ├── proxmox_hosts.yml.example
│   │       ├── lxc_services.yml.example
│   │       └── docker_vms.yml.example
│   ├── playbooks/
│   │   ├── bootstrap.yml
│   │   ├── deploy.yml
│   │   ├── rollback.yml
│   │   ├── smoke_test.yml
│   │   ├── run_backup.yml
│   │   └── update/
│   │       ├── all.yml
│   │       ├── proxmox_host.yml
│   │       ├── lxc_os.yml
│   │       ├── docker_engine.yml
│   │       ├── docker_images.yml
│   │       └── ollama.yml
│   └── roles/
│       ├── common/                   base OS, SSH, NTP, users
│       ├── proxmox-host/             Proxmox repos, GPU drivers, ZFS
│       ├── docker/                   Docker Engine install, pinned
│       ├── ollama/                   native systemd service
│       ├── dns/                      Technitium
│       ├── tailscale/
│       ├── minio/
│       ├── traefik/
│       ├── authentik/
│       ├── litellm/
│       ├── open-webui/
│       ├── prometheus/
│       ├── grafana/
│       ├── loki/
│       ├── n8n/
│       ├── coder/
│       ├── gitea/
│       ├── woodpecker/
│       ├── pbs/
│       └── sandbox/                  Proxmox API sandbox automation
│
├── docker/
│   ├── services-vm/
│   │   ├── compose.yml
│   │   └── .env.example              [E]
│   ├── agents-vm/
│   │   ├── compose.yml
│   │   └── .env.example              [E]
│   └── netboot/
│       ├── compose.yml
│       └── .env.example              [E]
│
├── configs/                          Jinja2 templates for service configs
│   ├── litellm/
│   │   └── config.yaml.j2
│   ├── traefik/
│   │   ├── traefik.yml.j2
│   │   └── dynamic/
│   │       ├── middlewares.yml.j2
│   │       └── routers.yml.j2        [G]
│   ├── prometheus/
│   │   ├── prometheus.yml.j2
│   │   └── alerts/
│   │       ├── services.yml
│   │       ├── infrastructure.yml
│   │       ├── gpu.yml
│   │       └── workspaces.yml
│   ├── loki/
│   │   └── loki.yml.j2
│   ├── authentik/
│   │   └── env.j2
│   ├── gitea/
│   │   └── app.ini.j2                headless init, no web wizard
│   ├── dnsmasq/
│   │   └── dnsmasq.conf.j2           [G] for NetBoot
│   └── netboot/
│       ├── nginx.conf.j2
│       ├── boot.ipxe.j2              default iPXE chainloader
│       └── node.ipxe.j2              [G] per-node iPXE script
│
├── secrets/
│   ├── README.md                     how to set up secrets
│   ├── .gitkeep
│   └── all.enc.env.example           [E] structure of secrets file
│
├── netboot/                          NetBoot server stack
│   ├── compose.yml
│   ├── tftp/
│   │   └── .gitkeep                  iPXE binaries go here (not in git)
│   └── http/
│       ├── .gitkeep
│       └── answer-files/
│           └── .gitkeep
│
├── .woodpecker/
│   ├── deploy.yml
│   ├── update.yml
│   └── scheduled/
│       ├── security-patches.yml
│       └── healthchecks.yml
│
└── docs/
    ├── architecture/
    │   ├── overview.md
    │   ├── network.md
    │   ├── services.md
    │   ├── security.md
    │   └── decisions/
    │       ├── README.md             ADR index and format guide
    │       ├── ADR-001-proxmox-hypervisor.md
    │       ├── ADR-002-lxc-vs-docker-placement.md
    │       ├── ADR-003-litellm-proxy-layer.md
    │       ├── ADR-004-minio-terraform-state.md
    │       ├── ADR-005-sops-age-secrets.md
    │       ├── ADR-006-flexible-node-placement.md
    │       ├── ADR-007-nomad-not-adopted.md
    │       ├── ADR-008-two-node-cluster-quorum.md
    │       ├── ADR-009-sandbox-persistence.md
    │       ├── ADR-010-cluster-quorum.md
    │       ├── ADR-011-source-available-license.md
    │       └── ADR-012-platform-not-toolkit.md
    ├── hardware/
    │   ├── requirements.md
    │   └── tiers.md
    ├── licensing.md
    ├── faq-licensing.md
    ├── getting-started/
    │   ├── prerequisites.md
    │   ├── secrets-setup.md
    │   ├── single-node.md
    │   ├── multi-node.md
    │   ├── apple-silicon-standalone.md
    │   ├── apple-silicon-hybrid.md
    │   ├── config-organization.md
    │   └── profiles/
    │       ├── minimal-personal.yml.example
    │       ├── full-homelab.yml.example
    │       ├── enterprise-existing-infra.yml.example
    │       ├── cloud-native.yml.example
    │       └── air-gapped.yml.example
    ├── operations/
    │   ├── runbooks/
    │   │   ├── README.md
    │   │   ├── add-a-model.md
    │   │   ├── update-services.md
    │   │   ├── update-proxmox.md
    │   │   ├── rollback.md
    │   │   ├── backup-restore.md
    │   │   ├── disaster-recovery.md
    │   │   ├── add-a-node.md
    │   │   ├── bootstrap-minio.md
    │   │   ├── first-run.md
    │   │   └── workspace-management.md
    │   └── reference/
    │       ├── service-ports.md
    │       ├── network-map.md
    │       └── model-manifest.md
    └── netboot/
        ├── overview.md
        └── tinkerbell.md
```

---

## Phase Execution Plan

### Phase 0 — Repository Foundation

**Produces:** Project skeleton, licensing, git configuration.

**Files to create:**
- `.gitignore` — comprehensive: `config.yml`, `secrets/*.env`,
  `*.tfvars` (but not `*.tfvars.example`), `packer-manifest.json`,
  `.bootstrap-state`, `__pycache__`, `.terraform/`, `*.pyc`,
  `.env` (but not `.env.example`), `scripts/providers/__pycache__`
- `.gitattributes` — consistent line endings, mark binary files
- `.sops.yaml` — template with placeholder age public key
- `LICENSE` — source available license text. Free for individuals and
  non-commercial use. Commercial use by legal entities requires a
  commercial license. See the conversation context for exact terms.
- `COMMERCIAL_LICENSE` — commercial license terms
- `NOTICE` — attribution notice
- `CONTRIBUTING.md` — contribution guide including CLA requirement
- `CHANGELOG.md` — empty initial changelog with Keep a Changelog format
- `versions.yml` — ALL versions pinned. See the versions table below.
- `secrets/README.md` — how to generate age keypair, encrypt secrets
- `secrets/.gitkeep`
- `secrets/all.enc.env.example` — structure showing all required env vars

**versions.yml must include:**

```yaml
proxmox:
  minimum_version: "8.1"
os:
  ubuntu_lts: "24.04"
  ubuntu_codename: "noble"
terraform:
  version: "1.10.3"
  providers:
    bpg_proxmox:  "0.66.3"
    authentik:    "2024.8.0"
    coder:        "2.1.3"
    local:        "2.5.1"
    null:         "3.2.2"
    random:       "3.6.0"
    tailscale:    "0.17.2"
packer:
  version: "1.11.0"
  plugins:
    proxmox: "1.1.8"
ansible:
  version: "10.3.0"
  collections:
    community.docker:     "3.10.4"
    community.postgresql: "3.4.0"
    community.general:    "9.1.0"
    ansible.posix:        "1.5.4"
images:
  traefik:              "traefik:v3.1.4"
  postgresql:           "postgres:16.4-alpine"
  redis:                "redis:7.4.0-alpine"
  authentik_server:     "ghcr.io/goauthentik/server:2024.8.3"
  authentik_worker:     "ghcr.io/goauthentik/server:2024.8.3"
  litellm:              "ghcr.io/berriai/litellm:v1.46.0"
  open_webui:           "ghcr.io/open-webui/open-webui:v0.3.35"
  prometheus:           "prom/prometheus:v2.54.1"
  grafana:              "grafana/grafana:11.2.0"
  loki:                 "grafana/loki:3.2.0"
  promtail:             "grafana/promtail:3.2.0"
  blackbox_exporter:    "prom/blackbox-exporter:v0.25.0"
  node_exporter:        "prom/node-exporter:v1.8.2"
  pushgateway:          "prom/pushgateway:v1.9.0"
  n8n:                  "n8nio/n8n:1.60.1"
  coder:                "ghcr.io/coder/coder:v2.14.2"
  code_server:          "codercom/code-server:4.92.2"
  open_hands:           "ghcr.io/all-hands-ai/openhands:0.14.0"
  gitea:                "gitea/gitea:1.22.3"
  woodpecker_server:    "woodpeckerci/woodpecker-server:v2.7.1"
  woodpecker_agent:     "woodpeckerci/woodpecker-agent:v2.7.1"
  minio:                "minio/minio:RELEASE.2024-10-02T17-50-41Z"
  technitium_dns:       "technitium/dns-server:12.3"
  uptime_kuma:          "louislam/uptime-kuma:1.23.15"
native:
  ollama:    "0.3.12"
  tailscale: "1.74.1"
python:
  pyyaml:           "6.0.2"
  jsonschema:       "4.23.0"
  boto3:            "1.35.33"
  psycopg2_binary:  "2.9.9"
  proxmoxer:        "2.0.1"
  httpx:            "0.27.2"
  fastapi:          "0.115.0"
  uvicorn:          "0.31.0"
  typer:            "0.12.5"
```

**Validation:**
```bash
git status --short   # only expected untracked files
cat versions.yml | python3 -c "import sys, yaml; yaml.safe_load(sys.stdin); print('OK')"
```

---

### Phase 1 — Python Foundation

**Produces:** Domain models, provider interfaces, registry, config loader.
These are the architectural contracts every subsequent phase depends on.

**Create in order:**

#### `scripts/models.py`
Pure data classes. No I/O, no providers, no imports outside stdlib and
typing. Contains:
- `WorkspaceStatus(str, Enum)`: running, complete, error, orphaned
- `ConversationStatus(str, Enum)`: active, closed, deleted, unknown
- `Workspace(dataclass)`: all fields from the database schema
- `WorkspaceAccess(dataclass)`: access log entry
- `TierConfig(dataclass)`: name, display_name, provider, config, metadata
- `PolicyMatch(dataclass)`: resolved context passed to policy evaluation
- `Policy(dataclass)`: name, match dict, action, to_tier

#### `scripts/providers/registry.py`
Provider registry using decorator pattern. Contains:
- `storage_provider(name)` — decorator to register storage providers
- `database_provider(name)` — decorator to register database providers
- `get_storage_provider(name)` — factory lookup with helpful error
- `get_database_provider(name)` — factory lookup with helpful error
- Both raise `ValueError` listing available providers when name not found

#### `scripts/providers/storage/base.py`
`StorageProvider(ABC)` with full docstring explaining extension contract:
- `store(task_id, source_path) -> str`
- `retrieve(task_id, destination, location_key=None) -> bool`
- `delete(task_id, location_key=None) -> bool`
- `exists(task_id, location_key=None) -> bool`
- `get_size_bytes(task_id, location_key=None) -> int`
- `list_workspaces() -> list[str]`
- `health_check() -> tuple[bool, str]` (default impl returns True, "ok")

#### `scripts/providers/database/base.py`
`WorkspaceRepository(ABC)` with full docstring explaining extension contract:
- `initialize() -> None` — create schema, idempotent
- `register(workspace: Workspace) -> None`
- `get(task_id: str) -> Optional[Workspace]`
- `update(task_id: str, **fields) -> None`
- `delete(task_id: str) -> None`
- `query(**filters) -> list[Workspace]`
- `record_access(access: WorkspaceAccess) -> None`
- `get_access_history(task_id, limit=50) -> list[WorkspaceAccess]`
- `health_check() -> tuple[bool, str]`

#### `scripts/config_loader.py`
Include-aware YAML loader supporting:
- `!include <path>` — single file, error if missing
- `!include_optional <path>` — single file, skip if missing
- `!include_dir <path>` — all .yml files in directory, merged
- `!include_glob <pattern>` — glob pattern, merged
- Circular include detection with clear error message
- Paths relative to including file's directory
- Public API: `load_raw(config_path) -> dict` and `load_string(content, root) -> dict`

#### `scripts/requirements.txt`
Pin all Python dependencies to exact versions from versions.yml:
```
PyYAML==6.0.2
jsonschema==4.23.0
boto3==1.35.33
psycopg2-binary==2.9.9
proxmoxer==2.0.1
httpx==0.27.2
fastapi==0.115.0
uvicorn==0.31.0
typer==0.12.5
```

**Validation:**
```bash
cd scripts
python3 -c "from models import Workspace, WorkspaceStatus; print('models OK')"
python3 -c "from providers.registry import storage_provider; print('registry OK')"
python3 -c "from config_loader import load_string; r = load_string('viceroy:\n  name: test'); print('loader OK')"
```

---

### Phase 2 — Storage Providers

**Produces:** `local` and `s3` storage provider implementations.

#### `scripts/providers/storage/local.py`
`@storage_provider("local")` — `LocalStorageProvider(StorageProvider)`:
- `__init__(config)`: set `self.root`, `self.compress`; create root dir
- Compressed storage: `tar.gz` archive via `tarfile`
- Uncompressed: `shutil.copytree`
- `health_check`: write/delete a test file

#### `scripts/providers/storage/s3.py`
`@storage_provider("s3")` — `S3StorageProvider(StorageProvider)`:
- `__init__(config)`: configure boto3 client with optional `endpoint_url`
- Import boto3 inside `__init__` with clear `ImportError` if missing
- `store`: upload all files preserving relative paths under prefix key
- `retrieve`: paginated list + download preserving structure
- `delete`: paginated list + batch delete (1000 per request)
- `health_check`: `head_bucket` call

**Validation:**
```bash
python3 -c "
from providers.registry import get_storage_provider
LocalP = get_storage_provider('local')
S3P = get_storage_provider('s3')
print(f'local: {LocalP.__name__}')
print(f's3: {S3P.__name__}')
print('storage providers OK')
"
```

---

### Phase 3 — Database Providers

**Produces:** SQLite and PostgreSQL repository implementations.

#### `scripts/providers/database/sql_base.py`
`SQLRepository(WorkspaceRepository)` — shared SQL implementation:
- DDL for `workspaces` and `workspace_access` tables
- `@abstractmethod _get_connection()` — subclasses provide driver
- `@abstractmethod _serial_type() -> str` — "INTEGER" or "SERIAL"
- All CRUD operations implemented using `?` placeholders (SQLite dialect)
- `_row_to_workspace(row) -> Workspace` deserialization
- `_row_to_access(row) -> WorkspaceAccess` deserialization

#### `scripts/providers/database/sqlite.py`
`@database_provider("sqlite")` — `SQLiteRepository(SQLRepository)`:
- `_get_connection()`: lazy `sqlite3.connect` with `row_factory`
- `_serial_type()`: returns `"INTEGER"`

#### `scripts/providers/database/postgresql.py`
`@database_provider("postgresql")` — `PostgreSQLRepository(SQLRepository)`:
- Import `psycopg2` inside `__init__` with clear `ImportError`
- Override SQL DDL to use `%s` placeholders (psycopg2 dialect)
- `_get_connection()`: reconnect if connection closed
- `_serial_type()`: returns `"SERIAL"`

**Validation:**
```bash
python3 -c "
import tempfile, os
from providers.registry import get_database_provider
SQLite = get_database_provider('sqlite')
with tempfile.TemporaryDirectory() as d:
    db = SQLite({'path': os.path.join(d, 'test.db')})
    db.initialize()
    db.initialize()  # must be idempotent
    print('sqlite OK')
PG = get_database_provider('postgresql')
print(f'postgresql registered: {PG.__name__}')
"
```

---

### Phase 4 — Config System

**Produces:** Config loader, validator, and config generator.

#### `scripts/config.py`
`load(config_path, versions_path) -> RuntimeConfig` pipeline:
1. `load_raw(config_path)` — resolves all includes
2. Load versions.yml, merge with `version_overrides`
3. `_resolve_secrets(config)` — replace `{from_env: VAR}` with env values,
   raise `EnvironmentError` with the variable name if not set
4. Instantiate all storage tier providers from config
5. Initialize database provider and call `repository.initialize()`
6. Parse all policies into `Policy` dataclasses
7. Return `RuntimeConfig` dataclass

`RuntimeConfig` contains:
- `tiers: dict[str, StorageProvider]`
- `tier_meta: dict[str, dict]`
- `tier_order: list[str]`
- `policies: list[Policy]`
- `repository: WorkspaceRepository`
- `pressure_rules: list[dict]`
- `versions: dict`
- `raw: dict` (full resolved config for downstream use)

#### `scripts/validate_config.py`
Full validation script. Validators (each a method on `ConfigValidator`):
- `_validate_schema()` — JSON Schema structural validation
- `_validate_networks()` — CIDR validity, no overlaps, gateways in range
- `_validate_node_addresses()` — nodes in management CIDR, one primary
- `_validate_service_addresses()` — services in correct VLANs
- `_validate_gpu_consistency()` — GPU nodes exist if GPU configured
- `_validate_models()` — VRAM requirements vs available VRAM
- `_validate_components()` — dependency rules, required fields per mode
- `_validate_storage()` — pool IDs unique, defaults reference valid pools
- `_validate_cluster()` — quorum warnings, shared storage for HA
- `_validate_subscription()` — key required if enterprise: true
- `_validate_service_names()` — no duplicate hostnames
- `_validate_versions()` — override keys exist in versions.yml

Exit 0 on success, 1 on errors, 2 on file not found or parse error.

#### `scripts/generate_configs.py`
Generates all downstream configs from the fully-resolved config:
- `terraform/environments/production.auto.tfvars`
- `ansible/inventory/hosts.yml`
- `ansible/inventory/group_vars/all.yml`
- `netboot/http/answer-files/<node>.toml` (for each node with netboot config)
- `netboot/tftp/nodes/<mac>.ipxe` (for each node with netboot config)
- `configs/resolved/` — Jinja2 templates rendered with config values

**Validation:**
```bash
cp config.yml.example config.yml
python3 scripts/validate_config.py --config config.yml
# Expect: ✓ Validation passed
python3 scripts/generate_configs.py --config config.yml
# Expect: ✓ All configs generated
ls terraform/environments/production.auto.tfvars
ls ansible/inventory/hosts.yml
rm config.yml  # clean up test
```

---

### Phase 5 — Core Scripts

**Produces:** `setup.sh`, sandbox scripts, model sync, smoke tests.

#### `setup.sh`
Entry point. Subcommands via `case` statement:
- `--validate` — run validate_config.py
- `--generate` — validate + generate_configs.py
- `--preflight` — validate + generate + check prerequisites
- `--deploy <phase|all>` — validate + generate + run phase(s)
- no args — interactive guided setup

Phases: `foundation`, `forge`, `gateway`, `agent`, `studio`, `watch`

Each phase function: run Terraform targets, run Ansible playbooks with
appropriate `--limit` and `--tags`, run `smoke_tests.sh --phase <name>`.

**Prerequisites check** (`phase_preflight`):
- terraform >= 1.10.0
- packer >= 1.11.0
- ansible >= 2.15
- age, sops, git
- python3 with pyyaml and jsonschema
- SSH access to Proxmox host (attempt connection)
- age private key present

#### `scripts/sandbox_create.py`
Creates a Proxmox LXC sandbox:
- Generates a `task_id` (UUID)
- Creates workspace directory structure on host
- Provisions LXC via Proxmox API (`proxmoxer`)
- Applies nftables network policy via `pct exec`
- Bind-mounts workspace output and input directories
- Registers in workspace database
- Returns connection details as JSON to stdout

#### `scripts/sandbox_destroy.py`
Destroys a sandbox:
- Extracts outputs (writes metadata with output file list)
- Stops LXC
- Deletes LXC via Proxmox API
- Updates workspace database (status: complete)
- Emits Prometheus metric via pushgateway

#### `scripts/sandbox_watchdog.py`
Runs as systemd timer every 60 seconds:
- Queries workspace database for expired sandboxes (TTL exceeded)
- Calls `sandbox_destroy.py` for each
- Emits Prometheus metrics (active count, expired count)

#### `scripts/model_sync.sh`
Ensures Ollama has exactly the models in `configs/model-manifest.txt`:
- Pulls models not currently loaded
- Reports (does not delete) models present but not in manifest
- Notifies if manifest and loaded models diverge

#### `scripts/smoke_tests.sh`
Phased test runner. `--phase <name>` runs only that phase's tests.
Test phases: `foundation`, `forge`, `gateway`, `agent`, `studio`, `watch`.
Each test: named with `check()` helper, records pass/fail.
On failure: exit 1. On success: exit 0 and push result to pushgateway.

Minimum checks per phase:
- `foundation`: DNS, Traefik, Tailscale, Authentik health endpoints
- `forge`: SSH to all configured nodes, Proxmox API reachable
- `gateway`: Ollama API tags endpoint, LiteLLM health, model inference
- `agent`: OpenHands API, sandbox create/destroy cycle
- `studio`: Coder API buildinfo, workspace template list
- `watch`: Prometheus targets, Grafana health, Loki ready

#### `scripts/gitea_init.py`
Headless Gitea initialization via API:
- Wait for Gitea to respond on health endpoint
- Create admin user (if not exists — idempotent)
- Create `viceroy-config` repository
- Configure Woodpecker OAuth2 application
- Set up repository webhooks
- Configure Renovate Bot user and token
- Output: Woodpecker OAuth credentials to stdout for use by bootstrap

#### `scripts/verify_woodpecker.py`
Verify Woodpecker CI picked up the repository after repo push:
- Poll Woodpecker API until repo appears or timeout
- Verify pipeline definitions are loaded
- Exit 0 on success, 1 on timeout

**Validation:**
```bash
bash -n setup.sh  # syntax check
python3 -m py_compile scripts/sandbox_create.py
python3 -m py_compile scripts/workspace_janitor.py
bash -n scripts/model_sync.sh
bash -n scripts/smoke_tests.sh
```

---

### Phase 6 — Workspace System

**Produces:** Workspace janitor and manager API.

#### `scripts/workspace_janitor.py`
Uses `RuntimeConfig` exclusively via provider interfaces:
- `StorageJanitor` class with `dry_run` flag
- `run()`: evaluate all workspaces, apply policies, process grace periods,
  respond to pressure, emit metrics
- `_build_match_context(ws) -> PolicyMatch`: queries Open WebUI API for
  conversation status (gracefully handles API unavailability)
- `_evaluate_policies(ctx) -> Optional[Policy]`: first-match-wins
- `_transition(ws, target_tier, policy_name)`: retrieve → store → delete
  sequence with rollback on failure
- `_process_grace_periods()`: delete workspaces past trash grace period
- `_respond_to_pressure()`: check disk usage, apply pressure rules
- `_emit_metrics()`: write to node_exporter textfile_collector directory

CLI: `--dry-run`, `--config`, `--run`, `--metrics`

#### `scripts/workspace_manager.py`
FastAPI application:
- `GET /workspaces` — list all with metadata
- `GET /workspaces/{task_id}` — workspace detail
- `GET /workspaces/{task_id}/outputs` — list output files
- `GET /workspaces/{task_id}/outputs/{path}` — download file
- `POST /workspaces/{task_id}/pin` — pin/unpin
- `POST /workspaces/{task_id}/restore` — restore from archive tier
- `DELETE /workspaces/{task_id}` — soft delete (to discarded tier)
- `GET /health` — health check
- `GET /metrics` — Prometheus metrics

Authentication: Bearer token from environment variable.

**Validation:**
```bash
python3 -m py_compile scripts/workspace_janitor.py
python3 -m py_compile scripts/workspace_manager.py
python3 -c "
import tempfile, os
os.environ['WORKSPACE_API_TOKEN'] = 'test'
from workspace_manager import app
print('workspace_manager imports OK')
"
```

---

### Phase 7 — Packer

**Produces:** Packer build definitions for all four image types.

All builds use `proxmox-iso` source for initial creation.
GPU and service builds use `proxmox-clone` source, cloning from base.
Workspace build uses `proxmox-clone` source, cloning from service.

`variables.pkr.hcl` contains:
- `proxmox_node`, `proxmox_api_url`, `proxmox_token` (sensitive)
- `ssh_public_key`, `ssh_private_key_file`
- Template IDs matching versions.yml packer section
- Ubuntu ISO URL and checksum

`builds/base/http/user-data` — cloud-init autoinstall:
- Creates `ubuntu` user with sudo
- Installs SSH public key
- Configures minimal packages
- Disables unattended-upgrades (Viceroy manages updates)

Each `scripts/*.sh` under builds:
- `set -euo pipefail`
- Idempotent where possible
- Log each step clearly

**Validation:**
```bash
cd packer
packer validate -var-file=variables.pkr.hcl.example builds/base/base.pkr.hcl
# Expect: The configuration is valid.
```

---

### Phase 8 — Terraform Modules

**Produces:** Complete Terraform modules and service definitions.

#### Module: `proxmox-lxc`
Variables: `hostname`, `target_node` (nullable), `ostemplate`, `cores`,
`memory`, `disk_size`, `ip_address`, `gateway`, `network_bridge`,
`privileged` (default false), `features`, `devices`, `startup_order`,
`startup_delay`, `tags`, `ssh_public_key`

Outputs: `vmid`, `hostname`, `ip_address`

#### Module: `proxmox-vm`
Variables: `name`, `target_node` (nullable), `template` (clone source),
`cores`, `memory`, `disk_size`, `ip_address`, `gateway`, `network_bridge`,
`startup_order`, `startup_delay`, `tags`, `ssh_public_key`, `cloudinit`

Outputs: `vmid`, `name`, `ip_address`

#### `terraform/cluster/network.tf`
Proxmox bridge interfaces: `vmbr0`, `vmbr1`, `vmbr2`.
Network topology from config variables.

#### `terraform/cluster/nodes.tf`
`locals` block defining `service_placement` map.
Node targeting: only `ollama` and GPU-dependent services pin to GPU node.
All others: `target_node = null`.

#### `terraform/services/`
Service definitions using modules. Every service references its IP
from a variable matching `services.<name>.ip` in config.

#### `terraform/authentik/main.tf`
All OIDC application definitions using `goauthentik/authentik` provider.
One `authentik_provider_oauth2` + `authentik_application` pair per service.
Services: Open WebUI, Grafana, Coder, n8n, Gitea, Woodpecker, LiteLLM dashboard.

#### `terraform/coder/templates/ai-dev/`
Complete Coder workspace template. Provisions a Proxmox VM via the
Proxmox Terraform provider. Includes `coder_agent`, four `coder_app`
resources (code-server, terminal, OpenHands, file manager).
`startup.sh` template installs code-server, Continue.dev, Aider, tmux,
and clones the configured repository.

**Validation:**
```bash
cd terraform
terraform init -backend=false
terraform validate
# Expect: Success! The configuration is valid.
```

---

### Phase 9 — Ansible Roles

**Produces:** Complete, idempotent Ansible roles for every service.

Every role must have: `defaults/main.yml`, `tasks/main.yml`,
`handlers/main.yml`, `meta/main.yml`.

#### Role: `common`
- OS packages: `curl wget git jq python3 python3-pip tmux`
- NTP via chrony, timezone from variable
- Create `viceroy` system user
- SSH hardening: disable password auth, root login only from specific IPs
- `ufw` firewall with deny-by-default, allow SSH

#### Role: `proxmox-host`
Tasks (tagged by subsection):
- `repos`: configure subscription or community repos per config
- `packages`: install `pve-headers`, base packages
- `gpu`: install NVIDIA drivers conditionally (when gpu.vendor == "nvidia")
- `zfs`: create ZFS pools and datasets from config
- `overcommit`: set kernel.overcommit_memory for ML workloads

#### Role: `docker`
- Add Docker APT repo
- Pin version from `versions.ansible.docker_version`
- Install `docker-ce`, `docker-ce-cli`, `docker-compose-plugin`
- Configure daemon: log rotation, default cgroup driver, data root
- Start and enable `docker.service`

#### Role: `ollama`
- Download binary from GitHub releases, exact version from versions.yml
- Install to `/usr/local/bin/ollama`
- Create `ollama` system user with GPU group membership
- Systemd service with `OLLAMA_HOST=0.0.0.0:11434` environment variable
- GPU device permissions

#### Role: `traefik`
- Deploy via Docker Compose on services-vm
- Static config from `configs/traefik/traefik.yml.j2`
- Dynamic config directory mounted as volume
- ACME challenge config (DNS-01) with email from config
- Forward auth middleware pointing at Authentik

#### Role: `authentik`
- Deploy PostgreSQL dependency check (wait for DB)
- Deploy via Docker Compose
- Wait for health endpoint before returning
- Authentik Terraform run (separate `authentik-terraform` tag)

#### Role: `litellm`
- Deploy via Docker Compose
- Config from `configs/litellm/config.yaml.j2`
- Template variables: all model IPs, commercial API keys, virtual keys
- LiteLLM database (separate PostgreSQL database on shared instance)

#### Role: `gitea`
- Pre-seed `app.ini` from template before first start
- `INSTALL_LOCK = true` — no web wizard
- Deploy via Docker Compose
- Wait for health endpoint
- Call `gitea_init.py` (tagged `gitea-init` — runs only on fresh installs)

#### Role: `sandbox`
- Install `proxmoxer` Python package
- Deploy `sandbox_create.py`, `sandbox_destroy.py`, `sandbox_watchdog.py`
- Install systemd timer for `sandbox_watchdog.service`
- Configure sudoers for the viceroy user to run Proxmox API commands

**Validation:**
```bash
ansible-lint ansible/roles/*/tasks/main.yml
# Roles are syntactically valid Ansible
python3 -c "
import yaml, glob
for f in glob.glob('ansible/roles/*/tasks/main.yml'):
    yaml.safe_load(open(f))
print('All role task files parse correctly')
"
```

---

### Phase 10 — Docker Compose Stacks

**Produces:** Complete Docker Compose definitions for services-vm and agents-vm.

#### `docker/services-vm/compose.yml`
Services (all with exact image versions from versions.yml):
- `postgresql` — shared database
- `redis` — Authentik session store
- `traefik` — reverse proxy
- `authentik-server`, `authentik-worker`
- `litellm`
- `open-webui`
- `prometheus`, `grafana`, `loki`, `promtail`, `blackbox-exporter`, `pushgateway`
- `n8n`
- `coder`
- `gitea`
- `woodpecker-server`, `woodpecker-agent`

Every service must have:
```yaml
restart: unless-stopped
mem_limit: <appropriate value>
cpus: <appropriate value>
logging:
  driver: json-file
  options:
    max-size: "10m"
    max-file: "3"
healthcheck:
  test: <appropriate check>
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 40s
```

#### `docker/agents-vm/compose.yml`
Services:
- `open-hands` — with `/var/run/docker.sock` mounted (needs own Docker daemon)
- `workspace-manager` — the FastAPI workspace management API

#### `docker/netboot/compose.yml`
Services:
- `dnsmasq` — `network_mode: host`, `cap_add: [NET_ADMIN, NET_BROADCAST, NET_RAW]`
- `nginx` — HTTP server for installer files and answer files
- `provision-api` — FastAPI callback receiver

**Validation:**
```bash
docker compose -f docker/services-vm/compose.yml config --quiet
docker compose -f docker/agents-vm/compose.yml config --quiet
docker compose -f docker/netboot/compose.yml config --quiet
# Expect: no output (quiet mode, exit 0 means valid)
```

---

### Phase 11 — Configuration Templates

**Produces:** Jinja2 templates for all service configurations.

All templates must:
- Generate syntactically valid output for all valid inputs
- Use only variables defined in `ansible/inventory/group_vars/all.yml.example`
- Begin with the "Generated by Viceroy" comment

#### `configs/litellm/config.yaml.j2`
Complete LiteLLM config with:
- `model_list`: one entry per model in `gateway.models.pull_on_setup`
  plus commercial models when enabled
- `router_settings`: from `gateway.routing`
- `general_settings`: budget controls, logging
- Virtual key definitions for each service

#### `configs/prometheus/prometheus.yml.j2`
Scrape configs for: node_exporter (all nodes), cAdvisor (all VMs),
Proxmox exporter, NVIDIA DCGM exporter (GPU nodes), blackbox HTTP checks,
blackbox TCP checks, all application /metrics endpoints.

#### `configs/prometheus/alerts/*.yml`
Alert rules for: service availability, disk usage (warn/critical),
GPU temperature, LiteLLM error rate, certificate expiry,
workspace storage pressure, janitor not running.

#### `configs/gitea/app.ini.j2`
Complete `app.ini` with `INSTALL_LOCK = true`. All sections:
`[database]`, `[server]`, `[security]`, `[oauth2]`, `[admin]`,
`[repository]`, `[service]`, `[log]`, `[metrics]`.

---

### Phase 12 — CI/CD Pipelines

**Produces:** Woodpecker pipelines and Renovate configuration.

#### `.woodpecker/deploy.yml`
Triggered on push to main. Steps:
1. `snapshot` — take PBS/ZFS snapshot of affected services
2. `generate` — run generate_configs.py
3. `validate` — run validate_config.py
4. `terraform` — terraform plan then apply
5. `ansible` — run deploy.yml playbook
6. `healthcheck` — run smoke_tests.sh
7. `rollback` — restore snapshot (runs only on failure of steps 5-6)

#### `.woodpecker/scheduled/security-patches.yml`
Cron: `0 2 * * 0` (Sunday 02:00).
Run `update/lxc-os.yml`, then `smoke_tests.sh`.
Notify on completion (success or failure).

#### `renovate.json`
Monitor: `docker/services-vm/compose.yml`, `docker/agents-vm/compose.yml`,
`versions.yml` (for native versions).
`automerge: false` for all packages.
`stabilityDays: 3` for Authentik.
`groupName: "docker images"`.

---

### Phase 13 — Documentation

**Produces:** Complete documentation set.

Every document must be accurate, not aspirational. Do not document features
that are not implemented. Do not promise behavior that the code does not
deliver.

#### `README.md`
Structure:
1. One-paragraph project description
2. Layers table (Forge, Gateway, Agent, Studio, Watch)
3. Hardware tier table with VRAM, model size, cost
4. Quick start (3 commands)
5. Links to key docs
6. License section

No more than two screenfuls on a laptop. If it is longer, cut it.

#### ADRs (all 12)
Each ADR follows the format: Status, Date, Context, Decision Drivers,
Options Considered (each with reasoning for rejection or acceptance),
Decision, Consequences (positive and negative), References.

ADRs must be honest about tradeoffs. If a decision has a real downside,
document it.

#### Runbooks
Follow the format from the conversation context: Purpose, When to Use,
Time Estimate, Prerequisites, Steps (with verification at each), After
Completion checklist, If Something Goes Wrong.

Every command in a runbook must be tested and correct.

#### Getting started guides
The single-node guide must walk through every setup step in order. Each
phase ends with a checkpoint validation the reader can run. The guide
explicitly states what will not work until the next phase is complete.

---

### Phase 14 — Integration Verification

**Produces:** Consistency report. No new files.

Trace these end-to-end paths and confirm every component is in place:

1. **Bootstrap path**: `config.yml` → `validate_config.py` passes →
   `generate_configs.py` produces all targets → `terraform apply` has
   all referenced modules → `ansible-playbook bootstrap.yml` has all
   referenced roles → `smoke_tests.sh` has tests for all services.

2. **Model request path**: User sends message in Open WebUI → Traefik
   routes to Open WebUI → Open WebUI calls LiteLLM endpoint →
   LiteLLM routes to Ollama → Ollama returns response. Confirm every
   IP, port, and service name is consistent through this chain.

3. **Agent sandbox path**: User assigns task via Open WebUI → n8n
   workflow triggered → `sandbox_create.py` called → Proxmox LXC
   provisioned → OpenHands connects to sandbox → Task runs →
   Output extracted → `sandbox_destroy.py` called → Workspace DB updated.

4. **Update path**: Renovate opens PR → Woodpecker validates →
   Merge triggers deploy pipeline → Snapshot taken → Images updated →
   Healthcheck runs → Success or rollback.

5. **External component path**: Confirm that setting
   `components.auth.mode: external` produces a config that does not
   deploy Authentik but does configure every service with external OIDC
   credentials.

Report any inconsistencies found as inline code comments in the relevant
files. Do not leave broken paths.

---

### Phase 2b — Test Suite (Unit Tests)

**Produces:** Unit test suite for all Python modules.
Write tests **alongside** the code they cover. Do not batch tests at the
end. After each module in Phases 1–6, write its unit tests immediately.
This phase documents what should have been written incrementally.

**Test structure to add to the file tree:**
```
tests/
├── conftest.py                   shared fixtures
├── unit/
│   ├── test_models.py
│   ├── test_config_loader.py
│   ├── test_validate_config.py
│   ├── test_generate_configs.py
│   ├── providers/
│   │   ├── test_storage_local.py
│   │   ├── test_storage_s3.py
│   │   ├── test_database_sqlite.py
│   │   └── test_database_postgresql.py
│   ├── test_workspace_janitor.py
│   └── test_workspace_manager.py
├── integration/
│   ├── conftest.py               Docker service container fixtures
│   ├── test_storage_integration.py
│   ├── test_database_integration.py
│   ├── test_workspace_lifecycle.py
│   └── test_config_pipeline.py
└── fixtures/
    ├── configs/
    │   ├── minimal.yml           minimal valid config for tests
    │   ├── full.yml              fully specified valid config
    │   └── invalid/              invalid configs triggering each error
    │       ├── overlapping-networks.yml
    │       ├── unknown-tier.yml
    │       ├── missing-gpu-node.yml
    │       └── vram-exceeded.yml
    └── docker-compose.yml        test infrastructure (MinIO + PostgreSQL)
```

**Test quality standards (non-negotiable):**

- Mock at the boundary. Mock the filesystem (`pathlib.Path.open`), network
  calls (`httpx.get`), Proxmox API (`proxmoxer.ProxmoxAPI`), and external
  process calls (`subprocess.run`). Never mock the code under test.
- Each test has one clear assertion about one behaviour.
- Test names describe what the test verifies:
  `test_local_provider_compresses_on_store_when_configured`
  not `test_local_provider_1`
- Every error path has a test. If the code raises an exception,
  there is a test that triggers that exception.
- Idempotency tests: any function that should be safe to call twice
  has a test that calls it twice and asserts the outcome is the same.

**High-value unit tests (must exist):**

```python
# test_config_loader.py
def test_include_resolves_nested_files()
def test_include_optional_skips_missing_file()
def test_include_dir_merges_dicts_from_directory()
def test_include_dir_concatenates_lists_from_directory()
def test_circular_include_raises_clear_error()
def test_include_path_relative_to_including_file()

# test_validate_config.py
def test_overlapping_networks_raises_error()
def test_service_ip_outside_services_cidr_raises_error()
def test_model_exceeding_vram_raises_error()
def test_enterprise_without_key_raises_error()
def test_ci_without_version_control_raises_error()
def test_pinned_workspace_retained_regardless_of_policy()
def test_duplicate_service_hostnames_raises_error()

# test_workspace_janitor.py
def test_pinned_workspace_skips_all_policies()
def test_first_matching_policy_wins()
def test_no_matching_policy_retains_workspace()
def test_transition_stores_before_deleting_source()
def test_transition_rolls_back_on_store_failure()
def test_grace_period_expired_workspace_is_purged()
def test_pressure_response_triggers_at_threshold()
def test_dry_run_makes_no_changes()

# test_storage_local.py
def test_store_creates_output_directory()
def test_store_with_compress_creates_archive()
def test_retrieve_decompresses_archive()
def test_get_size_bytes_recurses_subdirectories()
def test_delete_removes_entire_workspace_directory()
def test_health_check_fails_on_unwritable_root()

# test_storage_s3.py  (mocked boto3)
def test_store_uploads_all_files_with_correct_prefix()
def test_retrieve_downloads_preserving_structure()
def test_delete_uses_batch_delete_for_large_sets()
def test_exists_returns_false_for_unknown_workspace()
def test_health_check_fails_on_missing_bucket()
```

**`tests/conftest.py`** must provide:
- `minimal_config` fixture: loads `tests/fixtures/configs/minimal.yml`
- `full_config` fixture: loads `tests/fixtures/configs/full.yml`
- `tmp_storage_root` fixture: `tmp_path` subfolder for local storage tests
- `mock_proxmox` fixture: `MagicMock` of `proxmoxer.ProxmoxAPI`

**`pytest.ini` or `pyproject.toml` configuration:**
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--tb=short -q"
markers = [
    "integration: requires Docker service containers",
    "slow: takes more than 5 seconds",
]

[tool.coverage.run]
source = ["scripts"]
omit = ["scripts/netboot/*", "tests/*"]

[tool.coverage.report]
fail_under = 80
```

**Validation:**
```bash
pip install pytest pytest-cov pytest-mock --break-system-packages
python3 -m pytest tests/unit/ -v --cov=scripts --cov-report=term-missing
# Expect: all tests pass, coverage >= 80% for business logic modules
```

---

### Phase 2c — Integration Tests

**Produces:** Integration test suite using real service containers.

**`tests/integration/conftest.py`** provides:

```python
import pytest, boto3, psycopg2
from pathlib import Path

@pytest.fixture(scope="session")
def minio_client():
    """Real MinIO client. Requires MINIO_ENDPOINT env var."""
    endpoint = os.environ.get("MINIO_ENDPOINT", "http://localhost:9000")
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id="minioadmin",
        aws_secret_access_key="minioadmin",
        region_name="us-east-1",
    )

@pytest.fixture(scope="session")
def pg_connection():
    """Real PostgreSQL connection. Requires PG_HOST env var."""
    conn = psycopg2.connect(
        host=os.environ.get("PG_HOST", "localhost"),
        port=5432,
        database="test_viceroy",
        user="postgres",
        password="test",
    )
    yield conn
    conn.close()

@pytest.fixture
def s3_provider(minio_client, tmp_path):
    """S3 provider backed by real MinIO test instance."""
    bucket = f"test-{uuid.uuid4().hex[:8]}"
    minio_client.create_bucket(Bucket=bucket)
    yield S3StorageProvider({
        "endpoint": os.environ.get("MINIO_ENDPOINT", "http://localhost:9000"),
        "bucket": bucket,
        "credentials": {
            "access_key": "minioadmin",
            "secret_key": "minioadmin",
        }
    })
    # Cleanup: delete all objects and bucket
    ...
```

**`tests/fixtures/docker-compose.yml`** for local integration test runs:
```yaml
services:
  minio:
    image: "minio/minio:RELEASE.2024-10-02T17-50-41Z"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    command: server /data --console-address ":9001"
    ports: ["9000:9000"]
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 5s

  postgres:
    image: "postgres:16.4-alpine"
    environment:
      POSTGRES_PASSWORD: test
      POSTGRES_DB: test_viceroy
    ports: ["5432:5432"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
```

**High-value integration tests (must exist):**
```python
# test_storage_integration.py
def test_s3_round_trip_preserves_file_tree()
def test_s3_large_directory_uses_batch_delete()
def test_local_to_s3_transition_preserves_content()
def test_s3_to_local_restore_produces_identical_files()

# test_database_integration.py
def test_sqlite_round_trip_all_workspace_fields()
def test_postgresql_round_trip_all_workspace_fields()
def test_initialize_is_idempotent()
def test_query_filters_by_tier_and_status()
def test_access_log_ordered_newest_first()

# test_workspace_lifecycle.py
def test_full_lifecycle_create_complete_transition_restore()
def test_grace_period_expiry_purges_from_storage()
def test_pressure_response_moves_oldest_unaccessed()
def test_pinned_workspace_survives_pressure_response()
```

**Validation:**
```bash
# Run integration tests with real services
docker compose -f tests/fixtures/docker-compose.yml up -d
sleep 10
MINIO_ENDPOINT=http://localhost:9000 PG_HOST=localhost \
  python3 -m pytest tests/integration/ -v -m integration
docker compose -f tests/fixtures/docker-compose.yml down
```

---

### Phase 2d — Ansible Testing (Molecule)

**Produces:** Molecule test scenarios for each Ansible role.

Every role in `ansible/roles/` must have:
```
ansible/roles/<name>/
└── molecule/
    └── default/
        ├── molecule.yml
        ├── converge.yml
        └── verify.yml
```

**`molecule.yml`** standard template:
```yaml
dependency:
  name: galaxy
driver:
  name: docker
platforms:
  - name: instance
    image: geerlingguy/docker-ubuntu2404-ansible:latest
    command: /lib/systemd/systemd
    privileged: true
    volumes:
      - /sys/fs/cgroup:/sys/fs/cgroup:rw
provisioner:
  name: ansible
  options:
    diff: true
verifier:
  name: ansible
```

**`converge.yml`**: Run the role with minimal required variables.
**`verify.yml`**: Assert the expected state:
- Service is running (`systemctl is-active`)
- Port is listening (`wait_for port:`)
- Config file exists and contains expected content (`assert`)
- Idempotency: run converge again and assert `changed=0`

**Idempotency test (mandatory for every role):**
```yaml
# In verify.yml
- name: Run role again to verify idempotency
  import_role:
    name: "{{ role_under_test }}"
  register: idempotency_result

- name: Assert no changes on second run
  assert:
    that: not idempotency_result.changed
    msg: "Role is not idempotent — changes detected on second run"
```

---

### Phase 15 — Documentation Site

**Produces:** Complete publishable documentation using MkDocs + Material.

**Add to repo root:** `mkdocs.yml`

```yaml
site_name: Viceroy
site_description: Self-hosted AI infrastructure platform
site_url: https://OmniMata-Labs.github.io/viceroy/
repo_url: https://github.com/OmniMata-Labs/viceroy
repo_name: OmniMata-Labs/viceroy
docs_dir: docs

theme:
  name: material
  palette:
    - scheme: default
      toggle:
        icon: material/brightness-7
        name: Switch to dark mode
    - scheme: slate
      toggle:
        icon: material/brightness-4
        name: Switch to light mode
  features:
    - navigation.tabs
    - navigation.sections
    - navigation.expand
    - navigation.top
    - search.suggest
    - search.highlight
    - content.code.copy
    - content.code.annotate

plugins:
  - search
  - minify:
      minify_html: true

markdown_extensions:
  - admonition
  - pymdownx.details
  - pymdownx.superfences
  - pymdownx.tabbed:
      alternate_style: true
  - pymdownx.highlight:
      anchor_linenums: true
  - pymdownx.inlinehilite
  - attr_list
  - tables
  - toc:
      permalink: true

nav:
  - Home: index.md
  - Getting Started:
    - Overview: getting-started/index.md
    - Prerequisites: getting-started/prerequisites.md
    - Quick Start: getting-started/quickstart.md
    - Key Concepts: getting-started/concepts.md
    - Secrets Setup: getting-started/secrets-setup.md
    - Config Organization: getting-started/config-organization.md
  - Tutorials:
    - Your First Model: tutorials/first-model.md
    - Your First Agent Task: tutorials/first-agent.md
    - Your First Dev Workspace: tutorials/first-workspace.md
  - How-To:
    - Forge (Infrastructure):
      - Add a Node: how-to/forge/add-a-node.md
      - NetBoot Setup: how-to/forge/netboot.md
      - Cloud Deployment: how-to/forge/cloud.md
    - Gateway (Models):
      - Add a Model: how-to/gateway/add-a-model.md
      - Configure Routing: how-to/gateway/routing.md
      - Enable Commercial APIs: how-to/gateway/commercial-apis.md
    - Agent (Automation):
      - Run an Agent Task: how-to/agent/run-task.md
      - Configure Sandbox Profiles: how-to/agent/sandbox-profiles.md
      - Manage Workspace Storage: how-to/agent/storage.md
    - Studio (Dev Workspaces):
      - Create a Workspace: how-to/studio/create-workspace.md
      - Configure AI Tools: how-to/studio/ai-tools.md
      - Mobile Development: how-to/studio/mobile.md
    - Watch (Observability):
      - Configure Alerts: how-to/watch/alerts.md
      - External Monitoring: how-to/watch/external.md
  - Reference:
    - Configuration:
      - Overview: reference/config/index.md
      - viceroy: reference/config/viceroy.md
      - infrastructure: reference/config/infrastructure.md
      - network: reference/config/network.md
      - hardware: reference/config/hardware.md
      - netboot: reference/config/netboot.md
      - components: reference/config/components.md
      - forge: reference/config/forge.md
      - gateway: reference/config/gateway.md
      - agent: reference/config/agent.md
      - studio: reference/config/studio.md
      - watch: reference/config/watch.md
      - services: reference/config/services.md
      - version_overrides: reference/config/versions.md
    - CLI: reference/cli.md
    - Workspace API: reference/api.md
    - Layers: reference/layers.md
  - Operations:
    - Overview: operations/index.md
    - Runbooks:
      - Add a Model: operations/runbooks/add-a-model.md
      - Update Services: operations/runbooks/update-services.md
      - Update Proxmox: operations/runbooks/update-proxmox.md
      - Rollback: operations/runbooks/rollback.md
      - Backup & Restore: operations/runbooks/backup-restore.md
      - Disaster Recovery: operations/runbooks/disaster-recovery.md
      - Add a Node: operations/runbooks/add-a-node.md
      - First Run: operations/runbooks/first-run.md
    - Monitoring: operations/monitoring.md
    - Updates: operations/updates.md
    - Scaling: operations/scaling.md
  - Development:
    - Overview: development/index.md
    - Architecture: development/architecture.md
    - Contributing: development/contributing.md
    - Testing: development/testing.md
    - Extending:
      - Storage Providers: development/extending/storage-providers.md
      - Database Providers: development/extending/database-providers.md
    - Decisions: development/decisions/index.md
  - Deployment:
    - Single Node: deployment/single-node.md
    - Multi-Node: deployment/multi-node.md
    - Apple Silicon: deployment/apple-silicon.md
    - Cloud:
      - AWS: deployment/cloud/aws.md
      - Azure: deployment/cloud/azure.md
      - GCP: deployment/cloud/gcp.md
    - Kubernetes: deployment/kubernetes.md
  - Licensing: licensing.md
```

**Documentation standards:**

Every page follows the Diátaxis framework role for its section:
- **Tutorials** (`tutorials/`): Learning-oriented. Step-by-step. Reader follows along.
  Start with the outcome: "By the end of this tutorial, you will have X running."
  Never explain why in a tutorial — link to explanation docs for that.
- **How-To** (`how-to/`): Task-oriented. Goal-focused. Assumes competence.
  Title is always "How to <verb> <noun>". Skip the theory.
- **Reference** (`reference/`): Information-oriented. Complete. Accurate above all.
  Every config field: type, default, valid values, example, which components use it.
- **Explanation** (`development/architecture.md` etc.): Understanding-oriented.
  Answers "why". No instructions. Links to the how-to for action.

**`docs/reference/config/` — one page per config section:**
Each page documents every field in that config section:
```markdown
## `gateway.models.pull_on_setup`

**Type:** `list[string]`
**Default:** `[llama3.1:8b, qwen2.5-coder:7b]`
**Required:** No

List of Ollama model names pulled automatically during Phase 2 setup.

Models are validated against `hardware.gpu.vram_gb` at `viceroy validate` time.
An error is raised if any model's VRAM requirement exceeds available VRAM.

**Example:**
```yaml
gateway:
  models:
    pull_on_setup:
      - llama3.1:8b
      - qwen2.5-coder:32b
      - deepseek-r1:14b
```

**VRAM requirements:** See [hardware tiers](../../hardware/tiers.md).
```

**GitHub Actions for docs publishing:**
```yaml
# .github/workflows/docs.yml
on:
  push:
    branches: [main]
    paths: [docs/**, mkdocs.yml]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install mkdocs-material mkdocs-minify-plugin
      - run: mkdocs gh-deploy --force
```

**Add to file tree** (update Phase 13 docs section):
```
docs/
├── index.md
├── tutorials/
│   ├── first-model.md
│   ├── first-agent.md
│   └── first-workspace.md
├── how-to/
│   ├── forge/
│   ├── gateway/
│   ├── agent/
│   ├── studio/
│   └── watch/
├── reference/
│   ├── config/          (one .md per config section)
│   ├── cli.md
│   ├── api.md
│   └── layers.md
├── development/
│   ├── index.md
│   ├── architecture.md
│   ├── contributing.md
│   ├── testing.md
│   └── extending/
│       ├── storage-providers.md
│       └── database-providers.md
└── deployment/
    ├── single-node.md
    ├── multi-node.md
    ├── apple-silicon.md
    ├── cloud/
    └── kubernetes.md    (planned — see ADR-013)
```

---

### Kubernetes Consideration (ADR-013)

**Create `docs/architecture/decisions/ADR-013-kubernetes-deployment.md`:**

```markdown
# ADR-013: Kubernetes Deployment Support

**Status:** Planned (not implemented in v1)
**Date:** [date]

## Context

Kubernetes is a common deployment target in enterprise environments.
The question is whether Viceroy should support Kubernetes as an
infrastructure provider.

## Decision

Kubernetes is not implemented as a first-party provider in v1.
It is explicitly designed for as a future community extension.

## Reasoning

Proxmox and Kubernetes serve different layers. Proxmox is a hypervisor.
Kubernetes is an orchestration layer that runs on top of compute — including
Proxmox VMs. They are not alternatives for the same problem.

The components that would change for Kubernetes:
- Docker Compose → Helm charts
- Proxmox LXC sandboxes → gVisor/kata containers/KubeVirt
- LXC GPU passthrough → NVIDIA device plugin + node selectors
- Traefik on VM → Kubernetes Ingress
- Docker volumes → PersistentVolumeClaims

The sandbox architecture (agent layer) requires the most significant
rethinking. Ephemeral LXC containers with Proxmox-level network isolation
do not have a direct Kubernetes equivalent without specialized runtimes.

## Implementation Path for Community

1. Add `kubernetes` as a valid `infrastructure.provider` value
2. Provider validation returns "not yet implemented" with link to docs
3. The Docker Compose services layer is deliberately kept portable —
   any service with a Compose definition can be converted to a
   Kubernetes Deployment with minimal changes
4. `docs/deployment/kubernetes.md` documents the extension points
   and the expected Helm chart structure
```

**Add to `config.yml.example`** (in infrastructure section):
```yaml
  # ── Kubernetes (planned) ──────────────────────────────────────────────────
  # kubernetes:
  #   Status: Planned — not implemented in v1.
  #   See docs/deployment/kubernetes.md and ADR-013.
  #   context:         ""        # kubectl context name
  #   namespace:       viceroy
  #   storage_class:   standard
  #   gpu_node_selector:
  #     nvidia.com/gpu: "true"
```

**Add to `validate_config.py`:**
```python
if infra_provider == "kubernetes":
    self.error(
        "infrastructure.provider: kubernetes is planned but not yet "
        "implemented in this version of Viceroy. "
        "See docs/deployment/kubernetes.md for the implementation roadmap "
        "and how to contribute. "
        "Supported providers: proxmox, vsphere, hyperv, aws, azure, gcp, bare_metal"
    )
```

This way users who set `provider: kubernetes` get a clear, helpful error
rather than a confusing failure deep in the bootstrap process.

---

### Phase 16 — CI/CD for Tests

**Produces:** GitHub Actions workflows for all test categories.

**Add to file tree:**
```
.github/
└── workflows/
    ├── ci-unit.yml
    ├── ci-integration.yml
    ├── ci-ansible.yml
    ├── ci-terraform.yml
    ├── ci-e2e.yml
    └── docs.yml
```

#### `.github/workflows/ci-unit.yml`
```yaml
name: Unit Tests
on:
  push:
    paths: [scripts/**, tests/unit/**]
  pull_request:
    paths: [scripts/**, tests/unit/**]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install -r scripts/requirements.txt pytest pytest-cov pytest-mock
      - run: python3 -m pytest tests/unit/ -v --cov=scripts --cov-report=xml
      - uses: codecov/codecov-action@v4
```

#### `.github/workflows/ci-integration.yml`
```yaml
name: Integration Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      minio:
        image: minio/minio:RELEASE.2024-10-02T17-50-41Z
        env:
          MINIO_ROOT_USER: minioadmin
          MINIO_ROOT_PASSWORD: minioadmin
        ports: ["9000:9000"]
        options: --health-cmd "curl -f http://localhost:9000/minio/health/live"
      postgres:
        image: postgres:16.4-alpine
        env:
          POSTGRES_PASSWORD: test
          POSTGRES_DB: test_viceroy
        ports: ["5432:5432"]
        options: --health-cmd "pg_isready -U postgres"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install -r scripts/requirements.txt pytest pytest-mock
      - run: |
          MINIO_ENDPOINT=http://localhost:9000 \
          PG_HOST=localhost \
          python3 -m pytest tests/integration/ -v -m integration
```

#### `.github/workflows/ci-ansible.yml`
```yaml
name: Ansible Tests
on:
  push:
    paths: [ansible/**]
  pull_request:
    paths: [ansible/**]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install ansible-lint
      - run: ansible-lint ansible/

  molecule:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        role: [common, docker, ollama, gitea, traefik]
    steps:
      - uses: actions/checkout@v4
      - run: pip install molecule molecule-plugins[docker] ansible
      - run: cd ansible/roles/${{ matrix.role }} && molecule test
```

#### `.github/workflows/ci-terraform.yml`
```yaml
name: Terraform Validation
on:
  push:
    paths: [terraform/**]
  pull_request:
    paths: [terraform/**]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.10.3"
      - run: |
          cd terraform
          terraform init -backend=false
          terraform validate
          terraform fmt -check -recursive
```

**Validation:**
```bash
# Verify all workflow files are valid YAML
python3 -c "
import yaml, glob
for f in glob.glob('.github/workflows/*.yml'):
    yaml.safe_load(open(f))
    print(f'OK: {f}')
"
```

---

These are common mistakes that produce technically functional but
operationally fragile results.

```
❌ Using :latest for any Docker image
✓  Pin to exact version from versions.yml

❌ Hardcoding IPs, hostnames, or domains in non-config files
✓  Every value from config variables or template variables

❌ Writing stub implementations with TODO comments
✓  Implement completely or raise NotImplementedError with clear message

❌ Catching broad exceptions: except Exception as e: pass
✓  Catch specific exceptions, log them, re-raise or handle explicitly

❌ Using os.system() or subprocess.run(shell=True) for user input
✓  Use subprocess.run() with list arguments

❌ Creating Ansible tasks that are not idempotent
✓  Every task safe to run twice; use when:, creates:, changed_when:

❌ Generating Terraform configs with local state
✓  Always configure S3 backend pointing at MinIO

❌ Skipping healthchecks in Docker Compose services
✓  Every service has healthcheck defined

❌ Using Ansible's shell: module when a module exists
✓  Use apt:, systemd:, template:, copy:, etc.

❌ Writing documentation that describes aspirational features
✓  Only document what the code actually does

❌ Importing concrete provider classes in business logic
✓  Only use ABCs and the registry factory in orchestration code

❌ Putting personal values in example files
✓  All examples use generic RFC 1918 addresses and placeholder domains
```

---

## Resuming After Interruption

If the bootstrap process is interrupted, check `.bootstrap-state` to see
which phases completed. Run:

```bash
viceroy bootstrap --resume
```

This skips completed phases and continues from the last incomplete one.
Each phase is safe to run again from the beginning — all phases are
idempotent.

If a phase failed partway through:
1. Check the phase output for the error
2. Fix the underlying issue
3. Delete the phase entry from `.bootstrap-state`
4. Run `viceroy bootstrap --resume`

---

## Final Checklist Before Declaring Complete

- [ ] `viceroy validate` passes on `config.yml.example`
- [ ] `viceroy generate` produces all expected output files
- [ ] `terraform validate` passes with no errors
- [ ] `ansible-lint` passes with no errors on all roles
- [ ] All Docker Compose files pass `docker compose config --quiet`
- [ ] All Python files pass `python3 -m py_compile`
- [ ] All shell scripts pass `bash -n`
- [ ] All Packer templates pass `packer validate`
- [ ] No file contains a hardcoded IP address (run: `grep -r "10\.0\." . --include="*.tf" --include="*.py" --include="*.sh" | grep -v ".example" | grep -v "config.yml"`)
- [ ] No file contains a hardcoded version string outside versions.yml (run: `grep -r "v2\.[0-9]\+\.[0-9]\+" . --include="*.yml" | grep -v versions.yml | grep -v ".example"`)
- [ ] No secrets or credentials appear in any non-encrypted file
- [ ] README.md accurately describes what is implemented
- [ ] All 12 ADRs exist and are complete
- [ ] All runbooks in docs/operations/runbooks/ are complete
- [ ] Getting started guides tested against the actual implementation
