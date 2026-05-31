# ADR-003: LiteLLM Proxy Layer

**Status:** Accepted
**Date:** 2024-10-15

## Context

Viceroy serves AI models from multiple sources: local Ollama instances and optionally commercial APIs (Anthropic, OpenAI, Google). Consumers of these models include Open WebUI, OpenHands, Continue.dev, Aider, n8n workflows, and custom scripts. Each consumer would need to know which models are available, where they are hosted, and how to authenticate — creating tight coupling and configuration sprawl.

## Decision Drivers

- Multiple model consumers must access models through a single, consistent API
- Local and commercial models must be interchangeable without changing consumer configuration
- Budget controls are needed to prevent unexpected commercial API spending
- Per-service API keys (virtual keys) enable access control and usage tracking
- Routing strategies (failover, load balancing) must be centrally managed
- Adding or removing models should not require reconfiguring every consumer

## Options Considered

### Option A: Direct Ollama access

Each consumer connects directly to the Ollama API. Commercial APIs configured per-consumer.

Rejected: No unified API. Every consumer must be configured independently. No budget controls. No failover between local and commercial models. Adding a model requires touching every consumer's configuration.

### Option B: Custom proxy

Build a lightweight reverse proxy that routes model requests.

Rejected: Significant development and maintenance burden. LiteLLM already implements this well with an active open-source community. Building our own would be reinventing the wheel.

### Option C: LiteLLM proxy (chosen)

Deploy LiteLLM as a centralized model routing proxy. All consumers point to LiteLLM. LiteLLM routes to Ollama or commercial APIs based on model name and routing rules.

## Decision

All model requests route through **LiteLLM** as a proxy layer.

LiteLLM provides:

- **Unified OpenAI-compatible API** — all consumers use the same endpoint and API format
- **Virtual keys** — per-service API keys for access control and usage attribution
- **Budget controls** — daily spend limits with configurable actions (block, warn, log)
- **Routing strategies** — least-busy, round-robin, or latency-based across model instances
- **Fallback chains** — try local models first, fall back to commercial APIs
- **Model aliasing** — internal model names mapped to provider-specific identifiers

Configuration is generated from `config.yml` by `generate_configs.py`, producing `configs/litellm/config.yaml`.

## Consequences

### Positive

- Single endpoint for all model consumers — configuration is centralized
- Seamless failover from local to commercial models when local is unavailable
- Budget controls prevent surprise commercial API bills
- Virtual keys enable per-service access control and usage tracking
- Adding a model is a config change, not a multi-service reconfiguration
- LiteLLM is actively maintained with broad model provider support

### Negative

- Adds a network hop for every model request (latency impact is minimal for typical inference times)
- LiteLLM becomes a single point of failure for all model access — mitigated by healthchecks and restart policies
- LiteLLM's own configuration format must be generated from Viceroy's config
- Debugging model issues requires checking LiteLLM logs in addition to Ollama logs

## References

- [LiteLLM Documentation](https://docs.litellm.ai/)
- [LiteLLM Proxy Server](https://docs.litellm.ai/docs/simple_proxy)
- [LiteLLM Virtual Keys](https://docs.litellm.ai/docs/proxy/virtual_keys)
