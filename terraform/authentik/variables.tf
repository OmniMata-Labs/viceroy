# Authentik — variables

variable "authentik_url" {
  type        = string
  description = "Authentik server URL"
}

variable "authentik_token" {
  type        = string
  description = "Authentik API token"
  sensitive   = true
}

variable "domain" {
  type        = string
  description = "Base domain for all services"
  default     = "viceroy.local"
}

variable "services" {
  type = map(object({
    name          = string
    slug          = string
    redirect_uris = list(string)
    launch_url    = string
    icon          = optional(string, "")
  }))
  description = "OIDC application definitions"
  default     = {}
}
