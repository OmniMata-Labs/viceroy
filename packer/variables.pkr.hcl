# Packer variables shared across all builds

variable "proxmox_api_url" {
  type        = string
  description = "Proxmox API URL (e.g. https://10.0.0.1:8006/api2/json)"
}

variable "proxmox_api_token_id" {
  type        = string
  description = "Proxmox API token ID (e.g. root@pam!packer)"
}

variable "proxmox_api_token_secret" {
  type        = string
  description = "Proxmox API token secret"
  sensitive   = true
}

variable "proxmox_node" {
  type        = string
  description = "Target Proxmox node for template creation"
  default     = "pve01"
}

variable "proxmox_skip_tls_verify" {
  type        = bool
  description = "Skip TLS verification for Proxmox API"
  default     = true
}

variable "ssh_username" {
  type        = string
  description = "SSH username for provisioning"
  default     = "ubuntu"
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key to inject into templates"
}

variable "ssh_private_key_file" {
  type        = string
  description = "Path to SSH private key for provisioning"
  default     = "~/.ssh/id_ed25519"
}

variable "iso_url" {
  type        = string
  description = "Ubuntu Server ISO URL"
  default     = "https://releases.ubuntu.com/24.04/ubuntu-24.04-live-server-amd64.iso"
}

variable "iso_checksum" {
  type        = string
  description = "ISO checksum (sha256)"
  default     = "none"
}

variable "iso_storage_pool" {
  type        = string
  description = "Proxmox storage pool for ISOs"
  default     = "local"
}

variable "template_storage_pool" {
  type        = string
  description = "Proxmox storage pool for VM disks"
  default     = "local-lvm"
}

# Template IDs
variable "base_template_id" {
  type        = number
  description = "VMID for the base template"
  default     = 9000
}

variable "gpu_template_id" {
  type        = number
  description = "VMID for the GPU template"
  default     = 9001
}

variable "service_template_id" {
  type        = number
  description = "VMID for the service (Docker) template"
  default     = 9002
}

variable "workspace_template_id" {
  type        = number
  description = "VMID for the workspace template"
  default     = 9003
}
