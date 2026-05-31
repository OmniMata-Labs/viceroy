#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Workspace Template — code-server Installation
# ─────────────────────────────────────────────────────────────────────────────
# Installs code-server (VS Code in the browser) for developer workspaces.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Installing code-server..."

export DEBIAN_FRONTEND=noninteractive

# Install code-server via official install script
curl -fsSL https://code-server.dev/install.sh | sh

# Create systemd service for code-server
mkdir -p /etc/code-server
cat > /etc/code-server/config.yaml << 'EOF'
bind-addr: 0.0.0.0:8080
auth: none
cert: false
EOF

# Enable code-server service (will be configured per-user by Coder agent)
systemctl enable --now code-server@ubuntu 2>/dev/null || true

# Allow code-server through firewall
ufw allow 8080/tcp 2>/dev/null || true

echo ">>> code-server installed"
