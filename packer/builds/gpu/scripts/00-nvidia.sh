#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy GPU Template — NVIDIA Driver Installation
# ─────────────────────────────────────────────────────────────────────────────
# Installs NVIDIA drivers and CUDA toolkit for GPU passthrough workloads.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Installing NVIDIA drivers..."

export DEBIAN_FRONTEND=noninteractive

# Install prerequisites
apt-get update -y
apt-get install -y --no-install-recommends \
    build-essential \
    linux-headers-generic \
    dkms \
    pkg-config

# Add NVIDIA repository
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
    | gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg

curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
    | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
    | tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

# Install NVIDIA driver (headless server version)
apt-get update -y
apt-get install -y --no-install-recommends \
    nvidia-driver-535-server \
    nvidia-utils-535-server \
    nvidia-container-toolkit

# Configure NVIDIA container runtime
nvidia-ctk runtime configure --runtime=docker 2>/dev/null || true

# Create udev rules for GPU device permissions
cat > /etc/udev/rules.d/99-nvidia.rules << 'EOF'
# NVIDIA GPU device permissions for Viceroy
KERNEL=="nvidia*", MODE="0666"
KERNEL=="nvidiactl", MODE="0666"
KERNEL=="nvidia-uvm", MODE="0666"
KERNEL=="nvidia-uvm-tools", MODE="0666"
EOF

# Blacklist nouveau driver
cat > /etc/modprobe.d/blacklist-nouveau.conf << 'EOF'
blacklist nouveau
options nouveau modeset=0
EOF

update-initramfs -u

echo ">>> NVIDIA driver installation complete"
echo ">>> Note: A reboot is required for drivers to take effect"
