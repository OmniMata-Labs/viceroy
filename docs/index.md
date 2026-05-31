# Viceroy

**Self-hosted AI infrastructure platform.**

Deploy a complete AI development environment on your own hardware — model
serving, agent execution, developer workspaces, and observability —
configured from a single YAML file.

## Quick Start

```bash
cp config.yml.example config.yml
vi config.yml
./setup.sh --deploy all
```

## Layers

| Layer | Purpose | Components |
|-------|---------|------------|
| **Forge** | Infrastructure | Packer, Terraform, Ansible |
| **Gateway** | Model serving | Ollama, LiteLLM, Open WebUI |
| **Agent** | AI execution | OpenHands, sandboxes |
| **Studio** | Dev workspaces | Coder, code-server |
| **Watch** | Observability | Prometheus, Grafana, Loki |

Get started with the [prerequisites guide](getting-started/prerequisites.md).
