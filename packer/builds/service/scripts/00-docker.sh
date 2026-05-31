#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Service Template — Docker Engine Installation
# ─────────────────────────────────────────────────────────────────────────────
# Installs Docker Engine and Compose plugin from official Docker repository.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Installing Docker Engine..."

export DEBIAN_FRONTEND=noninteractive

# Add Docker's official GPG key
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

# Add Docker APT repository
echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
    https://download.docker.com/linux/ubuntu \
    $(. /etc/os-release && echo "${VERSION_CODENAME}") stable" | \
    tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update -y

# Install Docker Engine and plugins
apt-get install -y --no-install-recommends \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin

# Configure Docker daemon
mkdir -p /etc/docker
cat > /etc/docker/daemon.json << 'EOF'
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "storage-driver": "overlay2",
  "live-restore": true,
  "default-address-pools": [
    {
      "base": "172.17.0.0/16",
      "size": 24
    }
  ]
}
EOF

# Enable and start Docker
systemctl enable docker
systemctl start docker

# Add default user to docker group
usermod -aG docker ubuntu 2>/dev/null || true

echo ">>> Docker Engine installed"
docker --version
docker compose version
