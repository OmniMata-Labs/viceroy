# ADR-012: Platform, Not Toolkit

**Status:** Accepted
**Date:** 2024-10-15

## Context

There is a fundamental design choice between building Viceroy as a **toolkit** (a collection of composable tools that users assemble into their own architecture) or a **platform** (an opinionated, integrated system that users configure and deploy as a whole).

This decision affects everything: how config is structured, how components relate to each other, how documentation is written, and what the user experience looks like.

## Decision Drivers

- Target users are developers and homelab operators who want AI infrastructure, not infrastructure engineers who want building blocks
- The system has ~20 services with complex interdependencies — misconfigurations at integration points are the primary source of deployment failures
- Users should be productive quickly, not spend weeks assembling components
- The platform must still support replacing individual components with external alternatives (e.g., existing auth, existing database)

## Options Considered

### Option A: Toolkit approach

Provide independent modules for each service. Users choose which modules to use and configure integration points themselves. Terraform modules, Ansible roles, and Docker Compose files are usable independently.

Rejected: Integration is where complexity lives. A user who successfully deploys Ollama, LiteLLM, Authentik, and Traefik independently still needs to configure them to work together correctly: Traefik routes to LiteLLM, LiteLLM connects to Ollama, Authentik authenticates requests via Traefik forward auth, all services use the correct hostnames and ports. This integration work is the hard part, and a toolkit approach leaves it to the user.

### Option B: Platform approach (chosen)

Viceroy is a single system. Users configure `config.yml`, run `viceroy bootstrap`, and get a working platform. Components are pre-integrated with correct defaults. Individual components can be swapped for external alternatives via `mode: external`, but the integration points are managed by Viceroy.

## Decision

Viceroy is an **opinionated platform**, not a toolkit.

Key implications:

1. **Single config file**: Users edit `config.yml`, not twenty separate config files. Downstream configs are generated.

2. **Pre-integrated components**: LiteLLM already knows Ollama's address. Traefik already has routes for every service. Authentik already has OIDC applications for every service. Users don't configure integration points — Viceroy does.

3. **Opinionated defaults**: The platform makes choices (Traefik over nginx, Authentik over Keycloak, Gitea over full GitLab) and optimizes for those choices. Users can replace components via `mode: external` but cannot mix internal components arbitrarily.

4. **Validated configurations**: `viceroy validate` checks not just syntax but semantic consistency — network overlaps, VRAM requirements, dependency chains, service name uniqueness.

5. **Guided deployment**: `viceroy bootstrap` runs phases in the correct order, handling circular dependencies (MinIO → Terraform → everything else) automatically.

Trade: users cannot freely substitute internal components for alternative internal deployments (e.g., "I want Keycloak instead of Authentik managed by Viceroy"). They can use external Keycloak via `mode: external`, but Viceroy will not deploy and manage it internally. This is intentional — supporting every possible combination of internal services would make testing and documentation combinatorially complex.

## Consequences

### Positive

- Users go from `config.yml` to a working platform in hours, not weeks
- Integration errors are eliminated at the source — Viceroy generates correct configs
- Documentation can focus on operations (how to use it) rather than assembly (how to build it)
- Validation catches misconfiguration before deployment, not after
- The codebase is testable as a whole — integration tests cover real deployment paths

### Negative

- Users who want a different internal component (e.g., NGINX instead of Traefik) must use external mode and manage it themselves
- The platform's opinions may not match every user's preferences
- Changes to internal architecture require updating multiple integration points
- The platform is harder to contribute to than independent modules — contributors must understand the whole system

## References

- [config.yml.example](../../../config.yml.example) — the single configuration surface
- [Architecture Overview](../overview.md) — how the platform fits together
