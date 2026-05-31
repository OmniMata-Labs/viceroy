# Proxmox Network Module — variables

variable "node_name" {
  type        = string
  description = "Proxmox node name"
}

variable "bridges" {
  type = list(object({
    name      = string
    ports     = optional(string, "")
    vlan_aware = optional(bool, true)
    cidr      = optional(string, "")
    gateway   = optional(string, "")
    comment   = optional(string, "")
  }))
  description = "Network bridge configurations"
  default     = []
}
