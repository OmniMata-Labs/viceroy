# Viceroy Services — Platform layer
# MinIO (object storage) and PBS (Proxmox Backup Server) LXCs

variable "minio_ip" {
  type        = string
  description = "MinIO service IP address"
  default     = "10.0.0.5"
}

variable "minio_cores" {
  type        = number
  description = "MinIO LXC CPU cores"
  default     = 2
}

variable "minio_memory" {
  type        = number
  description = "MinIO LXC memory in MB"
  default     = 2048
}

variable "minio_disk" {
  type        = string
  description = "MinIO LXC disk size"
  default     = "64G"
}

variable "pbs_ip" {
  type        = string
  description = "PBS service IP address"
  default     = "10.0.0.6"
}

variable "pbs_cores" {
  type        = number
  description = "PBS container CPU cores"
  default     = 2
}

variable "pbs_memory" {
  type        = number
  description = "PBS container memory in MB"
  default     = 2048
}

# ── MinIO ────────────────────────────────────────────────────────────────────
# Note: MinIO LXC is bootstrapped outside Terraform initially (ADR-004).
# After bootstrap, Terraform manages its configuration going forward.
# This resource imports the existing MinIO LXC.

module "minio" {
  source = "../modules/proxmox-lxc"

  hostname       = "minio"
  target_node    = null
  ip_address     = "${var.minio_ip}/24"
  gateway        = var.management_gateway
  cores          = var.minio_cores
  memory         = var.minio_memory
  disk_size      = var.minio_disk
  network_bridge = "vmbr0"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  startup_order  = 5
  startup_delay  = 5
  description    = "Viceroy MinIO object storage (Terraform state backend)"

  tags = ["viceroy", "platform", "minio"]
}

# ── Proxmox Backup Server ───────────────────────────────────────────────────

module "pbs" {
  source = "../modules/proxmox-lxc"

  hostname       = "pbs"
  target_node    = null
  ip_address     = "${var.pbs_ip}/24"
  gateway        = var.management_gateway
  cores          = var.pbs_cores
  memory         = var.pbs_memory
  disk_size      = "32G"
  network_bridge = "vmbr0"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  startup_order  = 8
  startup_delay  = 5
  description    = "Proxmox Backup Server"

  tags = ["viceroy", "platform", "backup"]
}

# ── Sandbox Pool ─────────────────────────────────────────────────────────────

module "sandbox_pool" {
  source = "../modules/sandbox-pool"

  pool_name = "viceroy-sandboxes"
  comment   = "Agent sandbox containers managed by Viceroy"
}
