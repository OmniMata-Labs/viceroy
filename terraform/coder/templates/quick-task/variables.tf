# Coder Quick Task Workspace Template
# Lightweight ephemeral workspace for one-off tasks.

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
  description = "VMID of the service template"
  default     = 9002
}

variable "target_node" {
  type        = string
  description = "Proxmox node"
  default     = null
}

variable "storage_pool" {
  type        = string
  description = "Storage pool"
  default     = "local-lvm"
}

variable "network_bridge" {
  type        = string
  description = "Network bridge"
  default     = "vmbr1"
}
