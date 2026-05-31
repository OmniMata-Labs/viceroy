# Viceroy

**Self-hosted AI infrastructure platform.** Deploy a complete AI development
environment on your own hardware — model serving, agent execution, developer
workspaces, and observability — configured from a single YAML file.

## Layers

| Layer | Purpose | Key Components |
|-------|---------|----------------|
| **Forge** | Infrastructure provisioning | Packer → Terraform → Ansible |
| **Gateway** | Model serving and routing | Ollama + LiteLLM + Open WebUI |
| **Agent** | Autonomous AI execution | OpenHands + sandboxes + workspace lifecycle |
| **Studio** | Developer workspaces | Coder + code-server + Continue.dev |
| **Watch** | Observability | Prometheus + Grafana + Loki |

## Hardware Tiers

| Tier | GPU VRAM | Max Model Size | Approx. Cost |
|------|----------|----------------|-------------|
| Starter | 8 GB | 7B parameters | ~$800 |
| Standard | 16 GB | 14B parameters | ~$1,500 |
| Professional | 24 GB | 32B parameters | ~$2,500 |
| Enterprise | 48+ GB | 70B+ parameters | ~$5,000+ |

## Quick Start

```bash
# 1. Configure
cp config.yml.example config.yml
vi config.yml

# 2. Validate and generate
./setup.sh --generate

# 3. Deploy
./setup.sh --deploy all
```

## Documentation

- [Getting Started](docs/getting-started/prerequisites.md)
- [Architecture](docs/architecture/overview.md)
- [Operations Runbooks](docs/operations/runbooks/README.md)
- [Configuration Reference](docs/getting-started/config-organization.md)
- [Hardware Requirements](docs/hardware/requirements.md)

## License

Viceroy is **source-available** under a dual license:

- **Free** for individuals and non-commercial use
- **Commercial license required** for any commercial use by legal entities

See [LICENSE](LICENSE) for the full terms and [COMMERCIAL_LICENSE](COMMERCIAL_LICENSE)
for commercial licensing.

Contributions are welcome. By contributing, you agree to the
[Contributor License Agreement](CONTRIBUTING.md) which transfers IP ownership
to the project owners.
