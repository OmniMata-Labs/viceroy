# Coder Quick Task Workspace Template — main

provider "proxmox" {
  endpoint = var.proxmox_api_url
  username = var.proxmox_api_token_id
  password = var.proxmox_api_token_secret
  insecure = true
}

resource "coder_agent" "main" {
  arch = "amd64"
  os   = "linux"
  dir  = "/home/ubuntu"
}

resource "coder_app" "terminal" {
  agent_id     = coder_agent.main.id
  slug         = "terminal"
  display_name = "Terminal"
  icon         = "/icon/terminal.svg"
  url          = "http://localhost:13337/terminal"
  subdomain    = false
  share        = "owner"
}

resource "proxmox_virtual_environment_vm" "workspace" {
  count = data.coder_workspace.me.start_count

  name      = "quick-${data.coder_workspace_owner.me.name}-${data.coder_workspace.me.name}"
  node_name = var.target_node

  clone {
    vm_id = var.service_template_id
    full  = true
  }

  cpu {
    cores = 2
    type  = "host"
  }

  memory {
    dedicated = 2048
  }

  disk {
    datastore_id = var.storage_pool
    size          = 16
    interface     = "scsi0"
  }

  network_device {
    bridge = var.network_bridge
    model  = "virtio"
  }

  agent {
    enabled = true
  }

  started = true

  tags = ["viceroy", "workspace", "quick-task"]

  lifecycle {
    ignore_changes = [clone]
  }
}
