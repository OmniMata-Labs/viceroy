#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Viceroy Base Template — Security Hardening
# ─────────────────────────────────────────────────────────────────────────────
# Applies baseline security hardening for all Viceroy templates.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

echo ">>> Applying security hardening..."

# SSH hardening
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config
sed -i 's/^#\?PubkeyAuthentication.*/PubkeyAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?X11Forwarding.*/X11Forwarding no/' /etc/ssh/sshd_config
sed -i 's/^#\?MaxAuthTries.*/MaxAuthTries 3/' /etc/ssh/sshd_config
sed -i 's/^#\?ClientAliveInterval.*/ClientAliveInterval 300/' /etc/ssh/sshd_config
sed -i 's/^#\?ClientAliveCountMax.*/ClientAliveCountMax 2/' /etc/ssh/sshd_config

# UFW firewall — deny by default, allow SSH
ufw default deny incoming
ufw default allow outgoing
ufw allow ssh
echo "y" | ufw enable

# Kernel hardening via sysctl
cat > /etc/sysctl.d/99-viceroy-hardening.conf << 'EOF'
# Network hardening
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv6.conf.all.accept_redirects = 0
net.ipv6.conf.default.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.default.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.default.accept_source_route = 0
net.ipv4.conf.all.log_martians = 1
net.ipv4.conf.default.log_martians = 1
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.ipv4.icmp_ignore_bogus_error_responses = 1
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1
net.ipv4.tcp_syncookies = 1

# Disable IPv6 if not needed (configurable post-deploy)
# net.ipv6.conf.all.disable_ipv6 = 1
EOF

sysctl -p /etc/sysctl.d/99-viceroy-hardening.conf

# Set secure permissions on sensitive files
chmod 600 /etc/ssh/sshd_config
chmod 700 /root

echo ">>> Security hardening complete"
