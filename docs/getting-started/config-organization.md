# Config Organization

How `config.yml` is structured, how to split it across files, and how to use profiles for different deployment styles.

---

## Top-Level Sections

`config.yml` is organized into these sections:

| Section | Purpose |
|---------|---------|
| `viceroy` | Platform identity: name, domain, timezone, deployment model |
| `license` | License key and validation mode |
| `infrastructure` | Hypervisor provider (Proxmox, vSphere, cloud) and its settings |
| `network` | Three VLANs: management, services, agents |
| `hardware` | Tier selection, GPU configuration |
| `netboot` | Network boot for bare-metal provisioning (optional) |
| `components` | Mode selection (internal/external/disabled) for each service category |
| `forge` | Packer builds, Ansible connection settings |
| `gateway` | Models, routing strategy, commercial API keys |
| `agent` | Sandbox defaults, storage tiers, retention policies |
| `studio` | Coder workspace templates, AI tool configuration |
| `watch` | Retention periods, alert thresholds, notification channels |
| `services` | Per-service IP addresses, hostnames, display names |
| `version_overrides` | Override specific versions from `versions.yml` |

---

## Include System

For large configurations, split `config.yml` into multiple files using includes:

### `!include`

Include a single file. Error if the file does not exist.

```yaml
# config.yml
viceroy:
  name: viceroy
  domain: ai.local

infrastructure: !include infrastructure.yml
gateway: !include gateway.yml
services: !include services.yml
```

```yaml
# infrastructure.yml
provider: proxmox
proxmox:
  subscription:
    enterprise: false
  # ...
```

### `!include_optional`

Include a single file if it exists, skip silently if it does not.

```yaml
# Include local overrides that may not exist in all environments
overrides: !include_optional local-overrides.yml
```

### `!include_dir`

Include all `.yml` files in a directory. Files are merged into a single dict (or concatenated into a list, depending on context).

```yaml
# Include all files in the components/ directory
components: !include_dir components/
```

Directory structure:
```
components/
├── auth.yml
├── dns.yml
├── monitoring.yml
└── database.yml
```

### `!include_glob`

Include files matching a glob pattern, merged in alphabetical order.

```yaml
services: !include_glob services/*.yml
```

### Path resolution

Include paths are relative to the file containing the include directive. This works for nested includes:

```
config.yml                  # !include infra/proxmox.yml
├── infra/
│   └── proxmox.yml         # !include ../nodes/pve01.yml  (relative to infra/)
└── nodes/
    └── pve01.yml
```

### Circular include detection

The config loader detects circular includes and raises a clear error:

```
ERROR: Circular include detected: config.yml → infra.yml → shared.yml → config.yml
```

---

## Splitting a Large Config

A recommended directory structure for complex deployments:

```
config/
├── config.yml              # Main file with includes
├── infrastructure.yml      # Proxmox/cloud settings
├── network.yml             # VLAN definitions
├── hardware.yml            # GPU, tier
├── components/
│   ├── auth.yml
│   ├── dns.yml
│   ├── monitoring.yml
│   ├── database.yml
│   ├── backup.yml
│   └── secrets.yml
├── gateway.yml             # Models, routing, APIs
├── agent.yml               # Sandbox, storage tiers, policies
├── studio.yml              # Coder templates, AI tools
├── watch.yml               # Alerts, retention
└── services.yml            # IP assignments
```

Main config file:

```yaml
# config.yml
viceroy:
  name: viceroy
  domain: ai.local
  timezone: America/Chicago
  deployment_model: multi-node

infrastructure: !include infrastructure.yml
network: !include network.yml
hardware: !include hardware.yml
components: !include_dir components/
gateway: !include gateway.yml
agent: !include agent.yml
studio: !include studio.yml
watch: !include watch.yml
services: !include services.yml
```

---

## Version Overrides

`versions.yml` contains all software version pins. Override specific versions in `config.yml` without modifying `versions.yml`:

```yaml
version_overrides:
  images:
    open_webui: "ghcr.io/open-webui/open-webui:v0.4.0-beta"
  native:
    ollama: "0.4.0"
```

Overrides are merged on top of `versions.yml`. Only specify versions you want to change.

---

## Component Modes

Every component supports up to three modes:

| Mode | Behavior |
|------|----------|
| `internal` | Viceroy deploys and manages the service |
| `external` | Viceroy connects to your existing instance |
| `disabled` | Component is not used (not all components support this) |

Example — using an existing PostgreSQL database:

```yaml
components:
  database:
    mode: external
    external:
      host: "db.company.com"
      port: 5432
      ssl_mode: require
      admin_credentials:
        username: { from_env: DB_ADMIN_USER }
        password: { from_env: DB_ADMIN_PASSWORD }
```

When a component is set to `external`:

- Viceroy does not deploy that service
- All dependent services are configured to use the external endpoint
- Validation checks that required external fields are provided

---

## Profiles

Profiles are pre-configured `config.yml` templates for common deployment patterns. Copy one as your starting point:

```bash
cp docs/getting-started/profiles/minimal-personal.yml.example config.yml
```

Available profiles:

| Profile | Use Case |
|---------|----------|
| [minimal-personal](profiles/minimal-personal.yml.example) | Single node, personal use, minimal services |
| [full-homelab](profiles/full-homelab.yml.example) | Multi-node homelab, all services enabled |
| [enterprise-existing-infra](profiles/enterprise-existing-infra.yml.example) | Enterprise with external auth, DB, DNS |
| [cloud-native](profiles/cloud-native.yml.example) | Cloud provider deployment (AWS/Azure/GCP) |
| [air-gapped](profiles/air-gapped.yml.example) | No internet access, pre-cached everything |

---

## Validation

Always validate after editing config:

```bash
./setup.sh --validate
```

The validator checks:

- Required fields are present
- Network CIDRs do not overlap
- Service IPs are within correct VLANs
- GPU VRAM can support configured models
- Component dependencies are satisfied (e.g., CI requires version control)
- Referenced storage pools exist
- Node names match Proxmox hostnames

---

## Secrets Pattern

Sensitive values use the `from_env` pattern:

```yaml
password: { from_env: MY_SECRET }
```

At config load time, `{from_env: MY_SECRET}` is replaced with the value of the `MY_SECRET` environment variable. If the variable is not set, the config loader raises an error naming the missing variable.

Secrets are stored encrypted in `secrets/all.enc.env` and decrypted at deploy time. See [Secrets Setup](secrets-setup.md).

---

## Next Steps

- [Prerequisites](prerequisites.md) — Install required tools
- [Single-Node Deployment](single-node.md) — Deploy Viceroy
- [Profiles](profiles/) — Start from a pre-configured template
