# Workspace Management

## Purpose

Manage AI agent workspaces: view outputs, pin important results, restore archived workspaces, and clean up old data.

## When to Use

- Reviewing outputs from an agent task
- Preserving important workspace results from automatic cleanup
- Restoring a workspace that was archived to a cheaper storage tier
- Manually cleaning up workspaces

## Prerequisites

- Viceroy Agent layer deployed
- Workspace Manager API running on agents-vm
- API token configured (`WORKSPACE_API_TOKEN`)

---

## Workspace Lifecycle

```plaintext
Created → Running → Complete → [Policy Evaluation] → Archived/Deleted
                  → Error   → [Policy Evaluation] → Archived/Deleted
```

Workspaces move through storage tiers based on retention policies configured in `config.yml`:

| Tier         | Purpose                         | Typical Storage            |
|--------------|---------------------------------|----------------------------|
| primary      | Active and recently completed   | Local NVMe                 |
| nearline     | Older completed workspaces      | Local archive (compressed) |
| object-store | Long-term storage               | MinIO                      |
| offsite      | Cold archival                   | Backblaze B2               |
| discarded    | Pending permanent deletion      | Local trash                |

---

## Steps

### List all workspaces

```bash
curl -s -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces | jq '.[] | {id: .task_id, status, tier: .current_tier}'
```

### View workspace details

```bash
curl -s -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id> | jq
```

### List workspace outputs

```bash
curl -s -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id>/outputs | jq
```

### Download a specific output file

```bash
curl -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id>/outputs/path/to/file.txt \
  -o file.txt
```

### Pin a workspace

Pinned workspaces are exempt from all retention policies. They remain in their current tier indefinitely.

```bash
curl -X POST -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id>/pin
```

**Verify:** Workspace shows `pinned: true`:

```bash
curl -s -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id> | jq '.pinned'
```

### Unpin a workspace

```bash
curl -X POST -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"pinned": false}' \
  http://<agents-vm-ip>:8000/workspaces/<task-id>/pin
```

### Restore an archived workspace

Moves a workspace from a remote tier back to the primary tier:

```bash
curl -X POST -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id>/restore
```

This is an asynchronous operation for large workspaces. Check status:

```bash
curl -s -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id> | jq '.current_tier'
```

### Delete a workspace

Soft-delete moves the workspace to the `discarded` tier (trash). It will be permanently deleted after the grace period:

```bash
curl -X DELETE -H "Authorization: Bearer ${WORKSPACE_API_TOKEN}" \
  http://<agents-vm-ip>:8000/workspaces/<task-id>
```

---

## Using the Janitor

The workspace janitor runs automatically via systemd timer and applies retention policies. You can also run it manually:

### Dry run (preview changes)

```bash
python3 scripts/workspace_janitor.py --config config.yml --dry-run
```

This shows what the janitor would do without making changes.

### Manual run

```bash
python3 scripts/workspace_janitor.py --config config.yml --run
```

### Check metrics

```bash
python3 scripts/workspace_janitor.py --config config.yml --metrics
```

---

## Storage Pressure

When disk usage exceeds configured thresholds, the janitor automatically moves workspaces to cheaper tiers:

| Threshold | Action                                   |
|-----------|------------------------------------------|
| 80%       | Move oldest unaccessed to nearline       |
| 87%       | Move oldest unaccessed to object-store   |
| 94%       | Move oldest unpinned complete to offsite |

Pressure response never deletes data — it only moves it to cheaper storage.

Monitor storage usage in Grafana or check directly:

```bash
df -h /var/lib/viceroy/workspaces
```

---

## After Completion

- [ ] Desired workspaces are pinned
- [ ] Output files are downloaded
- [ ] Unwanted workspaces are cleaned up
- [ ] Storage usage is within healthy limits

## If Something Goes Wrong

### Restore fails

Check that the source tier is accessible:

```bash
# For MinIO
curl -f http://<minio-ip>:9000/minio/health/live

# For Backblaze
# Check credentials and connectivity
```

### Workspace shows "orphaned" status

Orphaned workspaces have no associated conversation in Open WebUI. This can happen if the conversation was deleted. The janitor handles orphaned workspaces per the retention policy — they are eventually archived.

### Disk space critically low

Run the janitor with pressure response immediately:

```bash
python3 scripts/workspace_janitor.py --config config.yml --run
```

If still critical, manually identify large workspaces:

```bash
du -sh /var/lib/viceroy/workspaces/* | sort -hr | head -20
```
