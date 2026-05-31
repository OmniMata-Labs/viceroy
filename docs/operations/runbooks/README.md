# Runbooks

Operational procedures for managing a Viceroy deployment. Each runbook is a tested, step-by-step guide for a specific task.

## Runbook Format

Every runbook follows this structure:

- **Purpose** — What this runbook accomplishes
- **When to Use** — Situations that call for this procedure
- **Prerequisites** — What you need before starting
- **Steps** — Numbered steps with verification at each stage
- **After Completion** — Post-procedure checklist
- **If Something Goes Wrong** — Recovery procedures

---

## Index

### Deployment

| Runbook                               | Purpose                                           |
|---------------------------------------|---------------------------------------------------|
| [First Run](first-run.md)             | Post-deployment verification and initial setup    |
| [Bootstrap MinIO](bootstrap-minio.md) | Solve the Terraform state chicken-and-egg problem |

### Day-to-Day Operations

| Runbook                                         | Purpose                                      |
|-------------------------------------------------|----------------------------------------------|
| [Add a Model](add-a-model.md)                   | Pull a new model into Ollama                 |
| [Workspace Management](workspace-management.md) | Pin, restore, delete, and inspect workspaces |

### Updates

| Runbook                               | Purpose                                    |
|---------------------------------------|--------------------------------------------|
| [Update Services](update-services.md) | Update Docker images for platform services |
| [Update Proxmox](update-proxmox.md)   | Update Proxmox VE on host nodes            |

### Infrastructure

| Runbook                     | Purpose                               |
|-----------------------------|---------------------------------------|
| [Add a Node](add-a-node.md) | Add a new Proxmox host to the cluster |

### Recovery

| Runbook                                   | Purpose                                      |
|-------------------------------------------|----------------------------------------------|
| [Rollback](rollback.md)                   | Reverse a failed deployment                  |
| [Backup & Restore](backup-restore.md)     | Backup and restore procedures                |
| [Disaster Recovery](disaster-recovery.md) | Full rebuild from config + secrets + backups |
