# Authentik OIDC Application Definitions
#
# One OAuth2 provider + application pair per service that needs SSO.
# Services: Open WebUI, Grafana, Coder, n8n, Gitea, Woodpecker, LiteLLM

provider "authentik" {
  url   = var.authentik_url
  token = var.authentik_token
}

# ── Authorization Flow ───────────────────────────────────────────────────────

data "authentik_flow" "default_authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_certificate_key_pair" "default" {
  name = "authentik Self-signed Certificate"
}

# ── OIDC Providers and Applications ──────────────────────────────────────────

locals {
  # Default OIDC applications if none specified via variables
  oidc_apps = length(var.services) > 0 ? var.services : {
    open_webui = {
      name          = "Open WebUI"
      slug          = "open-webui"
      redirect_uris = ["https://chat.${var.domain}/oauth/callback"]
      launch_url    = "https://chat.${var.domain}"
    }
    grafana = {
      name          = "Grafana"
      slug          = "grafana"
      redirect_uris = ["https://grafana.${var.domain}/login/generic_oauth"]
      launch_url    = "https://grafana.${var.domain}"
    }
    coder = {
      name          = "Coder"
      slug          = "coder"
      redirect_uris = ["https://coder.${var.domain}/api/v2/users/oidc/callback"]
      launch_url    = "https://coder.${var.domain}"
    }
    n8n = {
      name          = "n8n"
      slug          = "n8n"
      redirect_uris = ["https://n8n.${var.domain}/rest/oauth2-credential/callback"]
      launch_url    = "https://n8n.${var.domain}"
    }
    gitea = {
      name          = "Gitea"
      slug          = "gitea"
      redirect_uris = ["https://git.${var.domain}/user/oauth2/authentik/callback"]
      launch_url    = "https://git.${var.domain}"
    }
    woodpecker = {
      name          = "Woodpecker CI"
      slug          = "woodpecker"
      redirect_uris = ["https://ci.${var.domain}/authorize"]
      launch_url    = "https://ci.${var.domain}"
    }
    litellm = {
      name          = "LiteLLM"
      slug          = "litellm"
      redirect_uris = ["https://llm.${var.domain}/sso/callback"]
      launch_url    = "https://llm.${var.domain}"
    }
  }
}

resource "authentik_provider_oauth2" "provider" {
  for_each = local.oidc_apps

  name               = "${each.value.name} OIDC"
  authorization_flow = data.authentik_flow.default_authorization.id

  client_type = "confidential"

  redirect_uris = each.value.redirect_uris

  signing_key = data.authentik_certificate_key_pair.default.id

  property_mappings = [
    "goauthentik.io/providers/oauth2/scope-email",
    "goauthentik.io/providers/oauth2/scope-openid",
    "goauthentik.io/providers/oauth2/scope-profile",
  ]
}

resource "authentik_application" "app" {
  for_each = local.oidc_apps

  name              = each.value.name
  slug              = each.value.slug
  protocol_provider = authentik_provider_oauth2.provider[each.key].id
  meta_launch_url   = each.value.launch_url

  lifecycle {
    ignore_changes = [meta_icon]
  }
}

# ── Outputs ──────────────────────────────────────────────────────────────────

output "oidc_client_ids" {
  description = "OIDC client IDs for each application"
  value = {
    for key, provider in authentik_provider_oauth2.provider :
    key => provider.client_id
  }
}

output "oidc_client_secrets" {
  description = "OIDC client secrets for each application"
  value = {
    for key, provider in authentik_provider_oauth2.provider :
    key => provider.client_secret
  }
  sensitive = true
}
