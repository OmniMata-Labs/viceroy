# ADR-004: MinIO for Terraform State

**Status:** Accepted
**Date:** 2024-10-15

## Context

Terraform requires a state backend to track infrastructure resources. For a self-hosted platform, the state backend must itself be self-hosted — depending on a cloud provider for state storage defeats the purpose. However, Terraform must be initialized before it can create the state backend, creating a chicken-and-egg problem.

## Decision Drivers

- State backend must be self-hosted (no cloud dependency for core infrastructure)
- Must support Terraform's S3 backend protocol (the most widely supported remote backend)
- Must be simple to deploy on a single node
- Must survive Terraform's own management — Terraform should not be able to destroy its own state
- Bootstrap sequence must handle the circular dependency cleanly

## Options Considered

### Option A: Local file backend

Terraform state stored on the local filesystem.

Rejected: Not safe for multi-user or CI/CD environments. No locking. State file must be manually backed up. Lost state means Terraform loses track of all infrastructure.

### Option B: Consul backend

HashiCorp Consul as the state backend.

Rejected: Consul is a complex distributed system. Running it for a single purpose (Terraform state) is over-engineered. Adds operational burden disproportionate to the benefit.

### Option C: PostgreSQL backend

Use the shared PostgreSQL instance as the state backend.

Rejected: PostgreSQL runs on the services-vm, which is managed by Terraform. Terraform would be managing the system that stores its own state — a tighter circular dependency than necessary.

### Option D: MinIO S3 backend (chosen)

Deploy MinIO as a lightweight S3-compatible object store on the management VLAN. Use it as Terraform's S3 backend.

## Decision

Use **MinIO** as the S3 backend for Terraform state.

The bootstrap sequence resolves the circular dependency:

1. MinIO LXC is created via the Proxmox API directly (scripted, not Terraform)
2. MinIO is started with initial credentials
3. The Terraform state bucket is created
4. `terraform init` configures the S3 backend pointing at MinIO
5. Terraform manages everything else, including MinIO's ongoing configuration

MinIO is the **only** infrastructure component created outside of Terraform. This is an intentional, documented exception.

## Consequences

### Positive

- Fully self-hosted state backend — no cloud dependency
- S3 protocol is Terraform's best-supported remote backend
- MinIO is lightweight — runs on a single node with minimal resources
- State is stored separately from services-vm — Terraform cannot accidentally destroy its own state
- MinIO also serves as object storage for workspace archives and Loki log chunks

### Negative

- MinIO must be provisioned before Terraform can run — one manual/scripted bootstrap step
- MinIO failure makes Terraform state inaccessible (mitigated by regular state backups to PBS)
- Single-node MinIO has no replication — acceptable for homelab, but multi-node deployments should consider MinIO clustering

## References

- [Terraform S3 Backend](https://developer.hashicorp.com/terraform/language/settings/backends/s3)
- [MinIO Documentation](https://min.io/docs/minio/linux/index.html)
- [Bootstrap MinIO Runbook](../../operations/runbooks/bootstrap-minio.md)
