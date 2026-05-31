# Coder AI Dev Workspace Template — main

provider "proxmox" {
  endpoint = var.proxmox_api_url
  username = var.proxmox_api_token_id
  password = var.proxmox_api_token_secret
  insecure = true
}

resource "coder_agent" "main" {
  arch = "amd64"
  os   = "linux"
  dir  = "/home/ubuntu/workspace"

  startup_script = templatefile("${path.module}/scripts/startup.sh", {
    owner = data.coder_workspace_owner.me.name
  })

  metadata {
    key          = "cpu_usage"
    display_name = "CPU Usage"
    script       = "top -bn1 | grep 'Cpu(s)' | awk '{print $2}'"
    interval     = 10
    timeout      = 5
  }

  metadata {
    key          = "memory_usage"
    display_name = "Memory Usage"
    script       = "free -m | awk 'NR==2{printf \"%.1f%%\", $3*100/$2}'"
    interval     = 10
    timeout      = 5
  }

  metadata {
    key          = "disk_usage"
    display_name = "Disk Usage"
    script       = "df -h / | awk 'NR==2{print $5}'"
    interval     = 60
    timeout      = 5
  }
}

# code-server (VS Code in browser)
resource "coder_app" "code_server" {
  agent_id     = coder_agent.main.id
  slug         = "code-server"
  display_name = "VS Code"
  icon         = "/icon/code.svg"
  url          = "http://localhost:8080?folder=/home/ubuntu/workspace"
  subdomain    = true
  share        = "owner"
}

# Terminal
resource "coder_app" "terminal" {
  agent_id     = coder_agent.main.id
  slug         = "terminal"
  display_name = "Terminal"
  icon         = "/icon/terminal.svg"
  url          = "http://localhost:8080/proxy/8080/terminal"
  subdomain    = false
  share        = "owner"
}

# OpenHands (if available)
resource "coder_app" "openhands" {
  agent_id     = coder_agent.main.id
  slug         = "openhands"
  display_name = "OpenHands"
  icon         = "/icon/widgets.svg"
  url          = "http://localhost:3000"
  subdomain    = true
  share        = "owner"
}

# File manager
resource "coder_app" "filebrowser" {
  agent_id     = coder_agent.main.id
  slug         = "files"
  display_name = "Files"
  icon         = "/icon/folder.svg"
  url          = "http://localhost:8080/proxy/8080/?folder=/home/ubuntu"
  subdomain    = false
  share        = "owner"
}

# Proxmox VM resource
resource "proxmox_virtual_environment_vm" "workspace" {
  count = data.coder_workspace.me.start_count

  name      = "coder-${data.coder_workspace_owner.me.name}-${data.coder_workspace.me.name}"
  node_name = var.target_node

  clone {
    vm_id = var.service_template_id
    full  = true
  }

  cpu {
    cores = 4
    type  = "host"
  }

  memory {
    dedicated = 8192
  }

  disk {
    datastore_id = var.storage_pool
    size          = 64
    interface     = "scsi0"
  }

  network_device {
    bridge = var.network_bridge
    model  = "virtio"
  }

  agent {
    enabled = true
  }

  initialization {
    ip_config {
      ipv4 {
        address = "dhcp"
      }
    }

    dns {
      servers = [var.dns_server]
      domain  = var.domain
    }

    user_account {
      keys     = var.ssh_public_key != "" ? [var.ssh_public_key] : []
      username = "ubuntu"
    }

    user_data_file_id = proxmox_virtual_environment_file.cloud_init[0].id
  }

  started = true

  tags = ["viceroy", "workspace", "coder"]

  lifecycle {
    ignore_changes = [clone]
  }
}

resource "proxmox_virtual_environment_file" "cloud_init" {
  count = data.coder_workspace.me.start_count

  content_type = "snippets"
  datastore_id = "local"
  node_name    = var.target_node

  source_raw {
    data = templatefile("${path.module}/cloud-init.yml.tpl", {
      coder_agent_token = coder_agent.main.token
      coder_agent_url   = data.coder_workspace.me.access_url
    })
    file_name = "coder-${data.coder_workspace.me.id}-cloud-init.yml"
  }
}
