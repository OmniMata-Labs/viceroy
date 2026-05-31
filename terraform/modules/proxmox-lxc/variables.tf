# Proxmox LXC Module — variables

variable "hostname" {
  type        = string
  description = "Container hostname"
}

variable "target_node" {
  type        = string
  description = "Proxmox node to create the container on. Null for automatic placement."
  default     = null
}

variable "ostemplate" {
  type        = string
  description = "Container OS template (e.g. local:vztmpl/ubuntu-24.04-standard_24.04-2_amd64.tar.zst)"
  default     = "local:vztmpl/ubuntu-24.04-standard_24.04-2_amd64.tar.zst"
}

variable "cores" {
  type        = number
  description = "Number of CPU cores"
  default     = 2
}

variable "memory" {
  type        = number
  description = "Memory in MB"
  default     = 2048
}

variable "disk_size" {
  type        = string
  description = "Root disk size (e.g. 16G)"
  default     = "16G"
}

variable "ip_address" {
  type        = string
  description = "Static IP address with CIDR (e.g. 10.0.0.3/24)"
}

variable "gateway" {
  type        = string
  description = "Default gateway IP"
}

variable "network_bridge" {
  type        = string
  description = "Proxmox network bridge"
  default     = "vmbr0"
}

variable "privileged" {
  type        = bool
  description = "Whether the container is privileged"
  default     = false
}

variable "features" {
  type = object({
    nesting = optional(bool, true)
    fuse    = optional(bool, false)
    keyctl  = optional(bool, false)
    mount   = optional(list(string), [])
  })
  description = "Container feature flags"
  default     = { nesting = true }
}

variable "devices" {
  type = list(object({
    path = string
    mode = optional(string, "rw")
  }))
  description = "Device passthrough configurations (e.g. GPU devices)"
  default     = []
}

variable "startup_order" {
  type        = number
  description = "Boot order (lower = earlier)"
  default     = 100
}

variable "startup_delay" {
  type        = number
  description = "Delay in seconds after starting before the next container"
  default     = 0
}

variable "tags" {
  type        = list(string)
  description = "Tags for the container"
  default     = ["viceroy"]
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key to inject"
  default     = ""
}

variable "storage_pool" {
  type        = string
  description = "Storage pool for the root disk"
  default     = "local-lvm"
}

variable "nameserver" {
  type        = string
  description = "DNS nameserver"
  default     = ""
}

variable "searchdomain" {
  type        = string
  description = "DNS search domain"
  default     = ""
}

variable "description" {
  type        = string
  description = "Container description"
  default     = "Managed by Viceroy"
}
