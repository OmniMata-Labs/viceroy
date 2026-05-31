#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Coder Workspace Startup Script
# ─────────────────────────────────────────────────────────────────────────────
# Installs code-server, AI tools, and configures the dev environment.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

OWNER="${owner}"

echo ">>> Setting up workspace for ${OWNER}..."

# Install code-server if not present
if ! command -v code-server &>/dev/null; then
    curl -fsSL https://code-server.dev/install.sh | sh
fi

# Configure code-server
mkdir -p ~/.config/code-server
cat > ~/.config/code-server/config.yaml << 'EOF'
bind-addr: 0.0.0.0:8080
auth: none
cert: false
EOF

# Install VS Code extensions for AI development
code-server --install-extension continue.continue 2>/dev/null || true
code-server --install-extension ms-python.python 2>/dev/null || true
code-server --install-extension ms-toolsai.jupyter 2>/dev/null || true

# Install tmux configuration
cat > ~/.tmux.conf << 'EOF'
set -g mouse on
set -g history-limit 50000
set -g default-terminal "screen-256color"
set -ga terminal-overrides ",xterm-256color:Tc"
EOF

# Start code-server
code-server --disable-telemetry &

echo ">>> Workspace setup complete"
