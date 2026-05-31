# Viceroy Cluster — node definitions
#
# Service placement logic: only GPU-dependent services pin to GPU node.
# All others use target_node = null for automatic placement.

locals {
  # Identify the primary node
  primary_node = [for name, node in var.nodes : name if node.primary][0]

  # Identify the GPU node (if any)
  gpu_node = try([for name, node in var.nodes : name if node.gpu][0], null)

  # Service placement map
  # Only Ollama and GPU-dependent services pin to the GPU node.
  # All other services can run on any node.
  service_placement = {
    ollama     = local.gpu_node
    dns        = null
    tailscale  = null
    minio      = null
    services   = null
    agents     = null
  }
}
