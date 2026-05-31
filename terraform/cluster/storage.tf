# Viceroy Cluster — storage configuration

# Storage pool references are defined via variables.
# Actual ZFS pool creation is handled by the Ansible proxmox-host role,
# as Proxmox storage pools are a host-level configuration.
#
# This file reserves the configuration for any Terraform-managed
# storage resources (e.g., NFS mounts, Ceph pools).

# Example: shared NFS mount (uncomment if using NFS)
# resource "proxmox_virtual_environment_storage_nfs" "shared" {
#   for_each    = var.nodes
#   node_name   = each.key
#   storage_id  = "shared-nfs"
#   server      = var.nfs_server
#   export_path = var.nfs_export
#   content     = ["images", "iso", "vztmpl"]
# }
