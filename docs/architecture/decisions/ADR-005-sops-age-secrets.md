# ADR-005: SOPS + age for Secrets

**Status:** Accepted
**Date:** 2024-10-15

## Context

Viceroy requires a secrets management solution for API keys, database passwords, service tokens, and other sensitive values. The solution must work for individual users running a single-node homelab as well as small teams. Secrets must be encrypted at rest in the repository and decryptable only by authorized users.

## Decision Drivers

- Must be simple enough for a single user to set up and operate
- Must support encrypted secrets committed to git (secrets are version-controlled alongside config)
- Must not require running a separate service (no server component)
- Must support environment variable injection for scripts and Ansible
- Must be auditable — encrypted files can be diffed in git
- Key management must be straightforward

## Options Considered

### Option A: HashiCorp Vault

Full-featured secrets management platform. Dynamic secrets, lease management, audit logging.

Rejected: Running a Vault server is significant operational overhead for a homelab. Vault requires its own storage backend, unsealing on restart, and careful HA configuration. It is the right tool for enterprises with dedicated platform teams, but disproportionate complexity for Viceroy's target users. If users have existing Vault infrastructure, Viceroy supports it via `components.secrets.mode: vault`.

### Option B: SOPS with GPG

SOPS encryption using GPG keypairs.

Rejected as the default: GPG key management is notoriously complex. Key expiry, revocation, subkeys, and the web of trust add cognitive burden. GPG is supported by SOPS, but age provides a simpler experience for the same security properties.

### Option C: SOPS with age (chosen)

SOPS encryption using age keypairs. age is a modern, simple encryption tool with a single keypair (public key for encryption, private key for decryption).

### Option D: Ansible Vault

Ansible's built-in secret encryption.

Rejected: Only works within Ansible. Viceroy also needs secrets in Terraform variables, Docker Compose `.env` files, and Python scripts. Ansible Vault would leave gaps that require a second solution.

## Decision

Use **SOPS with age** as the default secrets management solution.

- `age-keygen` generates a keypair — one command, no configuration
- `.sops.yaml` defines which age public key encrypts each file
- `sops --encrypt` encrypts files; `sops --decrypt` decrypts them
- `sops exec-env` runs commands with decrypted secrets as environment variables
- Encrypted files are committed to git; only the private key must be protected

The `config.yml` format uses `{ from_env: VAR_NAME }` to reference secrets. At runtime, `config.py` resolves these by reading the corresponding environment variable, raising a clear `EnvironmentError` if it is not set.

## Consequences

### Positive

- Setup is one command: `age-keygen -o ~/.config/sops/age/keys.txt`
- No server component — SOPS is a CLI tool, age is a CLI tool
- Encrypted secrets are committed to git — version controlled and auditable
- `sops exec-env` integrates cleanly with any script or command
- age public keys can be shared freely; only the private key is sensitive
- Multiple recipients supported — add team members by adding their public key to `.sops.yaml`

### Negative

- No dynamic secrets — all secrets are static values (sufficient for Viceroy's use cases)
- No audit log of secret access (mitigated by git history showing who changed which secrets)
- Private key loss means secrets are unrecoverable — users must back up their age private key
- Rotating secrets requires re-encrypting the SOPS file and redeploying affected services

## References

- [SOPS Documentation](https://github.com/getsops/sops)
- [age Documentation](https://github.com/FiloSottile/age)
- [Secrets Setup Guide](../../getting-started/secrets-setup.md)
