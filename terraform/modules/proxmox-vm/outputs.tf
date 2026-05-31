# Proxmox VM Module — outputs

output "vmid" {
  description = "The VMID of the created VM"
  value       = proxmox_virtual_environment_vm.vm.id
}

output "name" {
  description = "The name of the VM"
  value       = var.name
}

output "ip_address" {
  description = "The IP address of the VM"
  value       = var.ip_address
}
