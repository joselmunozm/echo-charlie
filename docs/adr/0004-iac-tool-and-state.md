# ADR-0004: Infrastructure as code — OpenTofu with encrypted state in the private repo

- Status: Accepted (Jose, 2026-12-02, on the IaC spike's recommendation)
- Date: 2026-12-02
- Evidence: [IaC spike](../spikes/2026-12-iac.md), with sources for every verified fact below

Terms are explained in the [glossary](../design.md#glossary).

## Context

The Azure infrastructure is defined as code (infrastructure as code, IaC), with separate dev and prod environments. It is deployed from GitHub Actions with OIDC federation: Azure trusts GitHub's identity tokens, so no cloud credentials are stored. Terraform and OpenTofu (an open-source fork of Terraform with the same language, HCL) keep a **state** file that records what they created. State must persist between runs, must not live in the public repo in clear text, and must cost €0.

The project runs on an Azure "Try for free" trial, which is disabled after 30 days (verified, see the spike). Jose accepts that: the project is meant to finish within the trial, and if the subscription is disabled the resources are recreated in another subscription from this code. So state must survive the subscription being disabled, and recreating the environment must be one command.

## Options

| Option | State lives in | Cost | Main drawback |
|---|---|---|---|
| A. Terraform + HCP Terraform Free (HashiCorp's hosted service) | HCP, with locking | Free up to 500 resources | New account; whether sign-up asks for a card is unverified; the free plan already changed once (2026) |
| B. OpenTofu, state encrypted with its native state encryption, committed to the private data repo | `echo-charlie-data` | Free | No state locking |
| C. Terraform or OpenTofu + `azurerm` backend (Azure Blob Storage) | Inside the Azure subscription | Free only while an Azure free amount lasts | State is disabled together with the subscription |

## Decision

**B. OpenTofu, with state and plan files encrypted by OpenTofu's native state encryption, committed to the private repo `echo-charlie-data`.**

## Rationale

- Every fact it relies on is verified. It needs no new account and no card.
- Its cost does not depend on any Azure free amount.
- State lives outside the Azure subscription, so it survives the trial being disabled, and a redeploy to a new subscription starts from it.
- The HCL stays portable to Terraform (option A) if it is ever needed.

C is rejected: its state disappears with the subscription it describes.

## Consequences

- **No locking.** Apply only from CI, never from a laptop. A GitHub Actions `concurrency` group serialises runs of the deploy workflow.
- **Key loss loses the state.** The encryption key (passphrase for the `pbkdf2` key provider) is a GitHub Actions secret and is also kept in Jose's password manager. Losing it means re-importing every resource.
- **Azure SQL free offer is not in released `azurerm`** (provider PR still open, verified in the spike). The free database is created with the `azapi` provider, using the ARM properties `useFreeLimit` and `freeLimitExhaustionBehavior`. Those property names are unverified until the first `apply`.
- **`aztfexport` does not run with OpenTofu directly.** Use it only to learn what a portal-built resource looks like (`--hcl-only` with the Terraform CLI), then rewrite by hand. Review exported files for secrets before any commit.
- Modules avoid features exclusive to either Terraform or OpenTofu, except state encryption itself.
