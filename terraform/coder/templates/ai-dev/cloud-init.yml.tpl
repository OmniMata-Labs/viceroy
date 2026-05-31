#cloud-config
# Coder workspace cloud-init template
runcmd:
  - |
    # Install and start Coder agent
    export CODER_AGENT_TOKEN="${coder_agent_token}"
    export CODER_AGENT_URL="${coder_agent_url}"
    curl -fsSL "$${CODER_AGENT_URL}/bin/coder-linux-amd64" -o /usr/local/bin/coder
    chmod +x /usr/local/bin/coder
    sudo -u ubuntu /usr/local/bin/coder agent &
