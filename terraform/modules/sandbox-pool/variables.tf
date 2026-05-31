# Sandbox Pool Module — variables

variable "pool_name" {
  type        = string
  description = "Name of the Proxmox resource pool for sandboxes"
  default     = "viceroy-sandboxes"
}

variable "max_concurrent" {
  type        = number
  description = "Maximum concurrent sandbox containers"
  default     = 10
}

variable "default_ttl_minutes" {
  type        = number
  description = "Default sandbox TTL in minutes"
  default     = 480
}

variable "target_node" {
  type        = string
  description = "Preferred node for sandbox placement"
  default     = null
}

variable "network_bridge" {
  type        = string
  description = "Network bridge for sandbox containers"
  default     = "vmbr2"
}

variable "storage_pool" {
  type        = string
  description = "Storage pool for sandbox root disks"
  default     = "local-lvm"
}

variable "comment" {
  type        = string
  description = "Pool description"
  default     = "Viceroy agent sandbox pool"
}
