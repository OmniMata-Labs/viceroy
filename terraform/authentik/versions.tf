# Authentik Terraform provider — versions

terraform {
  required_version = ">= 1.10.0"

  required_providers {
    authentik = {
      source  = "goauthentik/authentik"
      version = "2024.8.0"
    }
  }
}
