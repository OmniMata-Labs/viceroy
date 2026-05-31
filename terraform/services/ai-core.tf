# Viceroy Services — AI Core layer
# Ollama LXC, services-vm (Docker), agents-vm (Docker)

variable "ollama_ip" {
  type        = string
  description = "Ollama service IP address"
  default     = "10.0.1.10"
}

variable "services_vm_ip" {
  type        = string
  description = "Services VM IP address"
  default     = "10.0.1.5"
}

variable "agents_vm_ip" {
  type        = string
  description = "Agents VM IP address"
  default     = "10.0.1.6"
}

variable "ollama_cores" {
  type        = number
  description = "Ollama LXC CPU cores"
  default     = 8
}

variable "ollama_memory" {
  type        = number
  description = "Ollama LXC memory in MB"
  default     = 16384
}

variable "services_vm_cores" {
  type        = number
  description = "Services VM CPU cores"
  default     = 8
}

variable "services_vm_memory" {
  type        = number
  description = "Services VM memory in MB"
  default     = 16384
}

variable "services_vm_disk" {
  type        = string
  description = "Services VM disk size"
  default     = "128G"
}

variable "agents_vm_cores" {
  type        = number
  description = "Agents VM CPU cores"
  default     = 4
}

variable "agents_vm_memory" {
  type        = number
  description = "Agents VM memory in MB"
  default     = 8192
}

variable "agents_vm_disk" {
  type        = string
  description = "Agents VM disk size"
  default     = "64G"
}

variable "gpu_node" {
  type        = string
  description = "GPU node name for Ollama placement"
  default     = null
}

# ── Ollama LXC ───────────────────────────────────────────────────────────────

module "ollama" {
  source = "../modules/proxmox-lxc"

  hostname       = "ollama"
  target_node    = var.gpu_node
  ip_address     = "${var.ollama_ip}/24"
  gateway        = var.services_gateway
  cores          = var.ollama_cores
  memory         = var.ollama_memory
  disk_size      = "64G"
  network_bridge = "vmbr1"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  startup_order  = 20
  startup_delay  = 10
  description    = "Viceroy Ollama model server (GPU)"

  features = {
    nesting = true
  }

  # GPU device passthrough configured in devices
  # /dev/nvidia* mapped, never PCIe passthrough
  devices = [
    { path = "/dev/nvidia0" },
    { path = "/dev/nvidiactl" },
    { path = "/dev/nvidia-uvm" },
    { path = "/dev/nvidia-uvm-tools" },
  ]

  tags = ["viceroy", "gateway", "ollama", "gpu"]
}

# ── Services VM ──────────────────────────────────────────────────────────────
# Hosts: Traefik, Authentik, LiteLLM, Open WebUI, Prometheus, Grafana,
#         Loki, n8n, Coder, Gitea, Woodpecker, PostgreSQL

module "services_vm" {
  source = "../modules/proxmox-vm"

  name           = "services-vm"
  target_node    = null
  template       = var.service_template_id
  cores          = var.services_vm_cores
  memory         = var.services_vm_memory
  disk_size      = var.services_vm_disk
  ip_address     = "${var.services_vm_ip}/24"
  gateway        = var.services_gateway
  network_bridge = "vmbr1"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  nameserver     = var.dns_service_ip
  searchdomain   = var.domain
  startup_order  = 30
  startup_delay  = 15
  description    = "Viceroy services VM — Docker Compose platform services"

  tags = ["viceroy", "services", "docker"]
}

# ── Agents VM ────────────────────────────────────────────────────────────────
# Separate Docker daemon so OpenHands can't affect platform services

module "agents_vm" {
  source = "../modules/proxmox-vm"

  name           = "agents-vm"
  target_node    = null
  template       = var.service_template_id
  cores          = var.agents_vm_cores
  memory         = var.agents_vm_memory
  disk_size      = var.agents_vm_disk
  ip_address     = "${var.agents_vm_ip}/24"
  gateway        = var.services_gateway
  network_bridge = "vmbr1"
  ssh_public_key = var.ssh_public_key
  storage_pool   = var.storage_pool
  nameserver     = var.dns_service_ip
  searchdomain   = var.domain
  startup_order  = 35
  startup_delay  = 5
  description    = "Viceroy agents VM — OpenHands with isolated Docker daemon"

  tags = ["viceroy", "agent", "docker"]
}
