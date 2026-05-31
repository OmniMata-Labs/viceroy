#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Base Template — System Update
# ─────────────────────────────────────────────────────────────────────────────
# Updates all system packages to latest versions.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Updating system packages..."

export DEBIAN_FRONTEND=noninteractive

# Wait for any locks to clear
while fuser /var/lib/dpkg/lock-frontend >/dev/null 2>&1; do
    echo "Waiting for dpkg lock..."
    sleep 5
done

apt-get update -y
apt-get upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold"
apt-get dist-upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold"

echo ">>> System update complete"
