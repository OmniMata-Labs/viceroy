# Sandbox Pool Module — resource pool for agent sandboxes
#
# Creates a Proxmox resource pool to organize sandbox containers.
# Individual sandboxes are created dynamically via the sandbox_create.py script.

resource "proxmox_virtual_environment_pool" "sandbox_pool" {
  pool_id = var.pool_name
  comment = var.comment
}
