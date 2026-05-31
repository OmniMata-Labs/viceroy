# Coder AI Dev Workspace Template
# Provisions a Proxmox VM for developer workspaces with AI tools.

terraform {
  required_providers {
    coder = {
      source  = "coder/coder"
      version = "2.1.3"
    }
    proxmox = {
      source  = "bpg/proxmox"
      version = "0.66.3"
    }
  }
}

data "coder_workspace" "me" {}
data "coder_workspace_owner" "me" {}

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

variable "service_template_id" {
  type        = number
  description = "VMID of the service template to clone"
  default     = 9002
}

variable "target_node" {
  type        = string
  description = "Proxmox node for workspace VMs"
  default     = null
}

variable "storage_pool" {
  type        = string
  description = "Storage pool for workspace disks"
  default     = "local-lvm"
}

variable "network_bridge" {
  type        = string
  description = "Network bridge for workspace VMs"
  default     = "vmbr1"
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key"
  default     = ""
}

variable "dns_server" {
  type        = string
  description = "DNS server IP"
  default     = "10.0.0.3"
}

variable "domain" {
  type        = string
  description = "Domain name"
  default     = "viceroy.local"
}
