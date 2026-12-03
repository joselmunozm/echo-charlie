# Spike for ADR-0004: the smallest config that proves the toolchain end to end.
# It creates ONE empty resource group (no cost) and nothing else.
# Not run yet: running it touches Jose's Azure subscription, so it needs his go-ahead.
# Written for OpenTofu (option B). For Terraform, delete the `encryption` block.

terraform {
  required_version = ">= 1.8"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  # Option B: local state, encrypted by OpenTofu, kept in the private data repo.
  # Unverified: that `var.*` is allowed here (early evaluation). Check
  # https://opentofu.org/docs/language/state/encryption/ before the first run.
  encryption {
    key_provider "pbkdf2" "main" {
      passphrase = var.state_passphrase
    }
    method "aes_gcm" "main" {
      keys = key_provider.pbkdf2.main
    }
    state {
      method   = method.aes_gcm.main
      enforced = true
    }
    plan {
      method   = method.aes_gcm.main
      enforced = true
    }
  }
}

# Auth comes from the environment: ARM_USE_OIDC, ARM_CLIENT_ID, ARM_TENANT_ID,
# ARM_SUBSCRIPTION_ID (set by the workflow). No secret in code.
provider "azurerm" {
  features {}
}

variable "state_passphrase" {
  type      = string
  sensitive = true
}

variable "location" {
  type = string
  # Not West Europe (see docs/design.md); the first free SQL database fixes the region.
}

resource "azurerm_resource_group" "spike" {
  name     = "rg-echo-charlie-spike-iac"
  location = var.location
}
