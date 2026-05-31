# Proxmox LXC Module — outputs

output "vmid" {
  description = "The VMID of the created container"
  value       = proxmox_virtual_environment_container.lxc.id
}

output "hostname" {
  description = "The hostname of the container"
  value       = var.hostname
}

output "ip_address" {
  description = "The IP address of the container"
  value       = var.ip_address
}
