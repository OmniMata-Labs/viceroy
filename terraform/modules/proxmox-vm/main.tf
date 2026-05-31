# Proxmox VM Module — main resource definition

resource "proxmox_virtual_environment_vm" "vm" {
  name        = var.name
  description = var.description
  node_name   = var.target_node

  clone {
    vm_id = var.template
    full  = true
  }

  cpu {
    cores = var.cores
    type  = var.cpu_type
  }

  memory {
    dedicated = var.memory
  }

  disk {
    datastore_id = var.storage_pool
    size          = tonumber(replace(var.disk_size, "G", ""))
    interface     = "scsi0"
  }

  network_device {
    bridge = var.network_bridge
    model  = "virtio"
  }

  agent {
    enabled = true
  }

  dynamic "initialization" {
    for_each = var.cloudinit ? [1] : []
    content {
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
        keys     = var.ssh_public_key != "" ? [var.ssh_public_key] : []
        username = "ubuntu"
      }
    }
  }

  startup {
    order = var.startup_order
    delay = var.startup_delay
  }

  started = true

  tags = var.tags

  lifecycle {
    ignore_changes = [
      clone,
    ]
  }
}
