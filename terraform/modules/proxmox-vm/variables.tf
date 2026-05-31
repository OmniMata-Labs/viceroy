# Proxmox VM Module — variables

variable "name" {
  type        = string
  description = "VM name"
}

variable "target_node" {
  type        = string
  description = "Proxmox node to create the VM on. Null for automatic placement."
  default     = null
}

variable "template" {
  type        = number
  description = "VMID of the template to clone from"
}

variable "cores" {
  type        = number
  description = "Number of CPU cores"
  default     = 4
}

variable "memory" {
  type        = number
  description = "Memory in MB"
  default     = 8192
}

variable "disk_size" {
  type        = string
  description = "Root disk size (e.g. 64G)"
  default     = "64G"
}

variable "ip_address" {
  type        = string
  description = "Static IP address with CIDR (e.g. 10.0.1.5/24)"
}

variable "gateway" {
  type        = string
  description = "Default gateway IP"
}

variable "network_bridge" {
  type        = string
  description = "Proxmox network bridge"
  default     = "vmbr1"
}

variable "startup_order" {
  type        = number
  description = "Boot order (lower = earlier)"
  default     = 200
}

variable "startup_delay" {
  type        = number
  description = "Delay in seconds after starting"
  default     = 0
}

variable "tags" {
  type        = list(string)
  description = "Tags for the VM"
  default     = ["viceroy"]
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key for cloud-init"
  default     = ""
}

variable "storage_pool" {
  type        = string
  description = "Storage pool for the root disk"
  default     = "local-lvm"
}

variable "nameserver" {
  type        = string
  description = "DNS nameserver for cloud-init"
  default     = ""
}

variable "searchdomain" {
  type        = string
  description = "DNS search domain"
  default     = ""
}

variable "description" {
  type        = string
  description = "VM description"
  default     = "Managed by Viceroy"
}

variable "cloudinit" {
  type        = bool
  description = "Enable cloud-init"
  default     = true
}

variable "cpu_type" {
  type        = string
  description = "CPU type (e.g. host, kvm64)"
  default     = "host"
}
