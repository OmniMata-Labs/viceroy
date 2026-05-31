#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Workspace Template — Developer Tools
# ─────────────────────────────────────────────────────────────────────────────
# Installs development tools for AI-assisted coding workspaces.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Installing developer tools..."

export DEBIAN_FRONTEND=noninteractive

# Node.js via NodeSource
curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt-get install -y --no-install-recommends nodejs

# Go (for various tools)
GO_VERSION="1.22.5"
curl -fsSL "https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz" | \
    tar -C /usr/local -xzf -
echo 'export PATH=$PATH:/usr/local/go/bin' > /etc/profile.d/golang.sh

# Rust (rustup for user)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | \
    su - ubuntu -c 'sh -s -- -y --default-toolchain stable --no-modify-path'

# Python development tools
pip3 install --break-system-packages \
    pipx \
    virtualenv \
    black \
    ruff \
    mypy

# CLI tools
apt-get install -y --no-install-recommends \
    ripgrep \
    fd-find \
    bat \
    fzf \
    tree \
    make \
    gcc \
    g++

# Create standard workspace directory structure
mkdir -p /home/ubuntu/workspace
mkdir -p /home/ubuntu/.local/bin
chown -R ubuntu:ubuntu /home/ubuntu/workspace
chown -R ubuntu:ubuntu /home/ubuntu/.local

echo ">>> Developer tools installed"
