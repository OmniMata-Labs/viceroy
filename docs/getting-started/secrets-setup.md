# Secrets Setup

Viceroy uses [SOPS](https://github.com/getsops/sops) with [age](https://github.com/FiloSottile/age) encryption to manage secrets. Secrets are encrypted at rest and decrypted only at deploy time.

---

## Step 1: Generate an age Keypair

```bash
age-keygen -o ~/.config/sops/age/keys.txt
```

This creates a keypair file. The output shows your public key:

```
# created: 2024-01-01T00:00:00Z
# public key: age1xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
AGE-SECRET-KEY-1XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
```

!!! warning "Back up your private key"
    Store `~/.config/sops/age/keys.txt` securely. If lost, all encrypted secrets become unrecoverable. Keep a copy in a password manager or offline backup.

Note the public key — you need it for the next step.

---

## Step 2: Configure SOPS

Edit `.sops.yaml` in the repository root. Replace the placeholder with your age public key:

```yaml
creation_rules:
  - path_regex: secrets/.*\.enc\.env$
    age: >-
      age1xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

---

## Step 3: Create the Secrets File

Copy the example secrets file:

```bash
cp secrets/all.enc.env.example secrets/all.enc.env
```

Edit `secrets/all.enc.env` with your actual values:

```bash
# ── Proxmox ──────────────────────────────────────────────────────────────
PROXMOX_API_TOKEN_ID=root@pam!viceroy
PROXMOX_API_TOKEN_SECRET=your-token-secret-here

# ── Authentik ────────────────────────────────────────────────────────────
AUTHENTIK_ADMIN_EMAIL=admin@yourdomain.com
AUTHENTIK_ADMIN_PASSWORD=your-strong-password-here
AUTHENTIK_BOOTSTRAP_TOKEN=your-bootstrap-token-here
AUTHENTIK_SECRET_KEY=your-random-secret-key-here

# ── PostgreSQL ───────────────────────────────────────────────────────────
POSTGRES_PASSWORD=your-database-password-here

# ── MinIO ────────────────────────────────────────────────────────────────
MINIO_ACCESS_KEY=your-minio-access-key
MINIO_SECRET_KEY=your-minio-secret-key

# ── Tailscale ────────────────────────────────────────────────────────────
TAILSCALE_AUTH_KEY=tskey-auth-your-key-here

# ── ACME / Let's Encrypt ────────────────────────────────────────────────
ACME_EMAIL=certs@yourdomain.com

# ── Commercial APIs (optional) ──────────────────────────────────────────
# ANTHROPIC_API_KEY=sk-ant-...
# OPENAI_API_KEY=sk-...

# ── Workspace API ────────────────────────────────────────────────────────
WORKSPACE_API_TOKEN=your-random-api-token
```

---

## Step 4: Encrypt the Secrets File

```bash
sops --encrypt --in-place secrets/all.enc.env
```

Verify it was encrypted:

```bash
head -5 secrets/all.enc.env
```

You should see SOPS metadata rather than plaintext values.

---

## Step 5: Verify Decryption

```bash
sops --decrypt secrets/all.enc.env | head -5
```

This should show your original plaintext values. If it fails, check that your age private key is at `~/.config/sops/age/keys.txt`.

---

## How Secrets Are Used

### In config.yml

Secrets are referenced using the `from_env` pattern:

```yaml
components:
  auth:
    internal:
      admin:
        password: { from_env: AUTHENTIK_ADMIN_PASSWORD }
```

### At deploy time

Viceroy decrypts secrets and exports them as environment variables before running Ansible or Terraform:

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy all'
```

The `setup.sh` script handles this automatically when you run `./setup.sh --deploy`.

### In scripts

Python scripts access secrets via `os.environ`:

```python
password = os.environ.get("AUTHENTIK_ADMIN_PASSWORD")
```

The config loader resolves `{from_env: VAR_NAME}` references automatically during config loading.

---

## Generating Strong Secrets

For passwords and tokens that need to be randomly generated:

```bash
# 32-character random password
openssl rand -base64 32

# UUID-style token
python3 -c "import uuid; print(uuid.uuid4())"

# Hex token
openssl rand -hex 32
```

---

## Multiple Environments

For separate staging and production secrets:

```bash
secrets/
├── production.enc.env
├── staging.enc.env
└── README.md
```

Update `.sops.yaml` to match:

```yaml
creation_rules:
  - path_regex: secrets/production\.enc\.env$
    age: age1_production_public_key
  - path_regex: secrets/staging\.enc\.env$
    age: age1_staging_public_key
```

---

## Rotating Secrets

To change a secret:

1. Decrypt: `sops secrets/all.enc.env`
2. Edit the value in your editor (SOPS opens `$EDITOR` automatically)
3. Save and close — SOPS re-encrypts on save
4. Redeploy affected services: `./setup.sh --deploy <phase>`

---

## Troubleshooting

### "no matching keys found"

Your age private key is missing or in the wrong location. Check:

```bash
ls -la ~/.config/sops/age/keys.txt
```

### "could not decrypt data key"

The file was encrypted with a different age public key. Re-encrypt with the correct key:

```bash
sops --decrypt --input-type dotenv --output-type dotenv secrets/all.enc.env > /tmp/secrets.tmp
sops --encrypt --input-type dotenv --output-type dotenv /tmp/secrets.tmp > secrets/all.enc.env
rm /tmp/secrets.tmp
```

### SOPS age key location

SOPS looks for age keys in this order:

1. `$SOPS_AGE_KEY` environment variable (inline key)
2. `$SOPS_AGE_KEY_FILE` environment variable (path to key file)
3. `~/.config/sops/age/keys.txt` (default location)

---

## Next Steps

- [Single-Node Deployment](single-node.md) — Deploy Viceroy
- [Config Organization](config-organization.md) — Understand config.yml structure
