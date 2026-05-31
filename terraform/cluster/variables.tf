# Viceroy Cluster — variables

variable "proxmox_api_url" {
  type        = string
  description = "Proxmox API URL"
}

variable "proxmox_api_token_id" {
  type        = string
  description = "Proxmox API token ID"
}

variable "proxmox_api_token_secret" {
  type        = string
  description = "Proxmox API token secret"
  sensitive   = true
}

variable "proxmox_skip_tls_verify" {
  type        = bool
  description = "Skip TLS verification"
  default     = true
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key for provisioned hosts"
}

variable "domain" {
  type        = string
  description = "Domain name for the Viceroy deployment"
  default     = "viceroy.local"
}

# Node configuration
variable "nodes" {
  type = map(object({
    ip       = string
    role     = string
    primary  = optional(bool, false)
    gpu      = optional(bool, false)
  }))
  description = "Proxmox node configuration"
}

# Network configuration
variable "management_cidr" {
  type        = string
  description = "Management network CIDR"
  default     = "10.0.0.0/24"
}

variable "management_gateway" {
  type        = string
  description = "Management network gateway"
  default     = "10.0.0.1"
}

variable "services_cidr" {
  type        = string
  description = "Services network CIDR"
  default     = "10.0.1.0/24"
}

variable "services_gateway" {
  type        = string
  description = "Services network gateway"
  default     = "10.0.1.1"
}

variable "sandbox_cidr" {
  type        = string
  description = "Sandbox network CIDR"
  default     = "10.0.2.0/24"
}

# Template IDs
variable "base_template_id" {
  type        = number
  description = "VMID of the base template"
  default     = 9000
}

variable "service_template_id" {
  type        = number
  description = "VMID of the service template"
  default     = 9002
}

# DNS
variable "dns_ip" {
  type        = string
  description = "DNS server IP"
  default     = "10.0.0.3"
}

variable "nameserver" {
  type        = string
  description = "Upstream DNS server"
  default     = ""
}

# Storage
variable "storage_pool" {
  type        = string
  description = "Default storage pool"
  default     = "local-lvm"
}
