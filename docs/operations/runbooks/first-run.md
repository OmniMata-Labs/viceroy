# First Run

## Purpose

Complete the post-deployment checklist after a fresh Viceroy installation. Verify all services, perform initial configuration, and confirm the system is ready for use.

## When to Use

- Immediately after completing `./setup.sh --deploy all` for the first time
- After a disaster recovery rebuild

## Prerequisites

- All deployment phases completed successfully
- `./scripts/smoke_tests.sh` passes

---

## Steps

### 1. Run full smoke tests

```bash
./scripts/smoke_tests.sh
```

**Verify:** All phases pass. If any fail, resolve issues before proceeding.

### 2. Access Authentik

Open `https://auth.<domain>` in your browser.

Log in with your admin credentials:

- **Email:** The value from `AUTHENTIK_ADMIN_EMAIL`
- **Password:** The value from `AUTHENTIK_ADMIN_PASSWORD`

**Verify:** Authentik admin interface loads. You see the Admin Interface with dashboards.

### 3. Verify Authentik applications

Navigate to **Applications → Applications** in Authentik.

Confirm all OIDC applications are registered:

- [ ] Open WebUI
- [ ] Grafana
- [ ] Coder
- [ ] n8n
- [ ] Gitea
- [ ] Woodpecker

Each should show status "Active" with a valid provider.

### 4. Access Open WebUI

Open `https://chat.<domain>`.

You will be redirected to Authentik for login. After authenticating, you should see the Open WebUI interface.

**Verify:** Start a conversation with the default model:

1. Select a model (e.g., `llama3.1:8b`)
2. Send a message: "Hello, please confirm you are working."
3. Receive a response

This confirms the full request path: Open WebUI → LiteLLM → Ollama → GPU → response.

### 5. Check Grafana dashboards

Open `https://watch.<domain>`.

Navigate to **Dashboards** and verify:

- [ ] Node Exporter dashboard shows host metrics
- [ ] Docker dashboard shows container metrics
- [ ] GPU dashboard shows temperature and utilization (if GPU present)
- [ ] All Prometheus targets are UP (Status → Targets)

### 6. Verify Loki log collection

In Grafana, go to **Explore → Loki**.

Run a query:

```plaintext
{job="varlogs"} |= "error"
```

**Verify:** Log entries appear, confirming Promtail is shipping logs to Loki.

### 7. Access Coder

Open `https://studio.<domain>`.

**Verify:**

1. Log in via Authentik
2. Click "Create Workspace"
3. Select the "AI-Assisted Development" template
4. Create a workspace with default settings
5. Wait for workspace to provision
6. Open the code-server IDE

### 8. Access Gitea

Open `https://code.<domain>`.

**Verify:**

1. Log in via Authentik
2. The `viceroy-config` repository exists
3. Repository contains pushed config files

### 9. Verify CI pipeline

Open `https://ci.<domain>`.

**Verify:**

1. Log in via Authentik
2. The `viceroy-config` repository is synced
3. Pipeline definitions are loaded

### 10. Test agent sandbox (optional)

Create a test sandbox to verify the agent layer:

```bash
python3 scripts/sandbox_create.py \
  --config config.yml \
  --profile default \
  --task-description "Test sandbox"
```

**Verify:** Sandbox LXC is created and accessible.

Clean up:

```bash
python3 scripts/sandbox_destroy.py --task-id <task-id-from-above>
```

### 11. Configure notification channels (optional)

If using alert notifications, update `config.yml` with your notification settings:

```yaml
watch:
  notifications:
    slack:
      enabled: true
      webhook_url: { from_env: SLACK_WEBHOOK_URL }
      channel: "#viceroy-alerts"
```

Regenerate and restart Prometheus:

```bash
./setup.sh --generate
ssh ubuntu@<services-vm-ip> "docker compose restart prometheus"
```

### 12. Create additional users

In Authentik, create user accounts for anyone who will use the platform:

1. Go to **Directory → Users → Create**
2. Set username, email, password
3. Assign to groups (e.g., `viceroy-users`)

Users will be able to log into all services via Authentik SSO.

---

## After Completion

- [ ] All smoke tests pass
- [ ] Authentik admin interface accessible
- [ ] OIDC applications registered for all services
- [ ] Open WebUI responds with model inference
- [ ] Grafana dashboards show live data
- [ ] Loki receives logs
- [ ] Coder workspace can be created
- [ ] Gitea repository is seeded
- [ ] Woodpecker CI is synced
- [ ] (Optional) Agent sandbox lifecycle works
- [ ] (Optional) Alert notifications configured
- [ ] User accounts created

## If Something Goes Wrong

### "502 Bad Gateway" on any service

The service may still be starting. Check Docker logs:

```bash
ssh ubuntu@<services-vm-ip> "docker compose ps"
ssh ubuntu@<services-vm-ip> "docker compose logs <service> --tail 30"
```

### Authentik SSO redirect fails

Verify the service URL matches the configured redirect URI. Check the Authentik application's provider settings.

### No data in Grafana

Verify Prometheus targets:

```bash
curl http://<services-vm-ip>:9090/api/v1/targets | jq '.data.activeTargets[] | {job: .labels.job, health: .health}'
```

### Model inference fails

Check the full chain:

```bash
# 1. Ollama
curl http://<ollama-ip>:11434/api/tags

# 2. LiteLLM
curl http://<litellm-ip>:4000/health

# 3. Open WebUI
curl http://<open-webui-ip>:3000/health
```
