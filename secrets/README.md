# Viceroy Secrets Management

## Overview

Viceroy uses [SOPS](https://github.com/getsops/sops) with
[age](https://github.com/FiloSottile/age) encryption for secrets
management. Secrets are encrypted at rest and stored in Git. They are
decrypted at runtime by authorized operators.

## Initial Setup

### 1. Install Prerequisites

```bash
# macOS
brew install age sops

# Ubuntu/Debian
sudo apt install age
# SOPS: download from https://github.com/getsops/sops/releases

# Verify
age --version
sops --version
```

### 2. Generate an age Keypair

```bash
mkdir -p ~/.config/sops/age
age-keygen -o ~/.config/sops/age/keys.txt
```

This outputs something like:

```
# created: 2024-01-01T00:00:00Z
# public key: age1xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
AGE-SECRET-KEY-1XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
```

**Save the public key.** You will need it for `.sops.yaml`.

**Protect the private key.** The file at `~/.config/sops/age/keys.txt`
must be kept secure. Back it up safely — if you lose it, you cannot
decrypt your secrets.

### 3. Configure SOPS

Edit `.sops.yaml` in the repository root. Replace the placeholder public
key with your actual age public key:

```yaml
creation_rules:
  - path_regex: secrets/.*\.enc\.env$
    age: "age1your-actual-public-key-here"
```

### 4. Create Your Secrets File

```bash
cp secrets/all.enc.env.example secrets/all.enc.env
```

Edit `secrets/all.enc.env` with your actual secret values, then encrypt:

```bash
sops --encrypt --in-place secrets/all.enc.env
```

### 5. Verify Encryption

```bash
# Should show encrypted content
cat secrets/all.enc.env

# Should show decrypted content (requires private key)
sops --decrypt secrets/all.enc.env
```

## Usage

### Decrypting for Use

Viceroy scripts use `sops exec-env` to inject secrets as environment
variables:

```bash
sops exec-env secrets/all.enc.env './setup.sh --deploy all'
```

### Editing Secrets

```bash
sops secrets/all.enc.env
```

This opens your `$EDITOR` with the decrypted content. On save, SOPS
re-encrypts automatically.

### Adding a Team Member

Add their age public key to `.sops.yaml`:

```yaml
creation_rules:
  - path_regex: secrets/.*\.enc\.env$
    age: "age1your-key,age1their-key"
```

Then re-encrypt all secrets files:

```bash
sops updatekeys secrets/all.enc.env
```

### Rotating Keys

1. Generate a new keypair.
2. Update `.sops.yaml` with the new public key.
3. Re-encrypt: `sops updatekeys secrets/all.enc.env`
4. Securely destroy the old private key.

## File Structure

```
secrets/
├── README.md              This file
├── .gitkeep               Keeps the directory in Git
└── all.enc.env.example    Template showing required variables
```

The actual `all.enc.env` file is `.gitignored` when unencrypted. Only
the SOPS-encrypted version should ever be committed.
