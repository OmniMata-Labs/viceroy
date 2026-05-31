#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Base Template — Essential Packages
# ─────────────────────────────────────────────────────────────────────────────
# Installs packages required by all Viceroy templates.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Installing essential packages..."

export DEBIAN_FRONTEND=noninteractive

apt-get install -y --no-install-recommends \
    curl \
    wget \
    git \
    jq \
    python3 \
    python3-pip \
    python3-venv \
    tmux \
    htop \
    iotop \
    sysstat \
    chrony \
    qemu-guest-agent \
    ca-certificates \
    gnupg \
    lsb-release \
    apt-transport-https \
    software-properties-common \
    unzip \
    rsync \
    net-tools \
    dnsutils \
    iputils-ping \
    traceroute \
    nfs-common \
    open-iscsi \
    ufw

# Enable qemu-guest-agent
systemctl enable qemu-guest-agent

# Enable chrony
systemctl enable chrony

echo ">>> Essential packages installed"
