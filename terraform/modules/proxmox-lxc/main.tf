# Proxmox LXC Module — main resource definition

resource "proxmox_virtual_environment_container" "lxc" {
  description = var.description
  node_name   = var.target_node

  initialization {
    hostname = var.hostname

    ip_config {
      ipv4 {
        address = var.ip_address
        gateway = var.gateway
      }
    }

    dns {
      servers = var.nameserver != "" ? [var.nameserver] : null
      domain  = var.searchdomain != "" ? var.searchdomain : null
    }

    user_account {
      keys = var.ssh_public_key != "" ? [var.ssh_public_key] : []
    }
  }

  operating_system {
    template_file_id = var.ostemplate
    type             = "ubuntu"
  }

  cpu {
    cores = var.cores
  }

  memory {
    dedicated = var.memory
  }

  disk {
    datastore_id = var.storage_pool
    size          = tonumber(replace(var.disk_size, "G", ""))
  }

  network_interface {
    name   = "eth0"
    bridge = var.network_bridge
  }

  features {
    nesting = var.features.nesting
    fuse    = var.features.fuse
    keyctl  = var.features.keyctl
    mount   = var.features.mount
  }

  unprivileged = !var.privileged

  startup {
    order = var.startup_order
    delay = var.startup_delay
  }

  started = true

  tags = var.tags

  lifecycle {
    ignore_changes = [
      # Ignore changes to template after creation
      operating_system,
    ]
  }
}
