# Viceroy Services — Foundation layer
# DNS (Technitium) and Tailscale LXC containers

variable "dns_service_ip" {
  type        = string
  description = "DNS service IP address"
  default     = "10.0.0.3"
}

variable "tailscale_service_ip" {
  type        = string
  description = "Tailscale service IP address"
  default     = "10.0.0.4"
}

variable "dns_cores" {
  type        = number
  description = "DNS container CPU cores"
  default     = 1
}

variable "dns_memory" {
  type        = number
  description = "DNS container memory in MB"
  default     = 512
}

variable "tailscale_cores" {
  type        = number
  description = "Tailscale container CPU cores"
  default     = 1
}

variable "tailscale_memory" {
  type        = number
  description = "Tailscale container memory in MB"
  default     = 256
}

# ── DNS (Technitium) ─────────────────────────────────────────────────────────

module "dns" {
  source = "../modules/proxmox-lxc"

  hostname       = "dns"
  target_node    = null
  ip_address     = "${var.dns_service_ip}/24"
  gateway        = var.management_gateway
  cores          = var.dns_cores
  memory         = var.dns_memory
  disk_size      = "8G"
  network_bridge = "vmbr0"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  startup_order  = 10
  startup_delay  = 5
  description    = "Viceroy DNS server (Technitium)"

  tags = ["viceroy", "foundation", "dns"]
}

# ── Tailscale ────────────────────────────────────────────────────────────────

module "tailscale" {
  source = "../modules/proxmox-lxc"

  hostname       = "tailscale"
  target_node    = null
  ip_address     = "${var.tailscale_service_ip}/24"
  gateway        = var.management_gateway
  cores          = var.tailscale_cores
  memory         = var.tailscale_memory
  disk_size      = "4G"
  network_bridge = "vmbr0"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  startup_order  = 15
  startup_delay  = 5
  description    = "Viceroy Tailscale gateway"

  features = {
    nesting = true
  }

  tags = ["viceroy", "foundation", "tailscale"]
}
