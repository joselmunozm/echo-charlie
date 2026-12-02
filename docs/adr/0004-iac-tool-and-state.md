# ADR-0004: Infrastructure as code — HCP Terraform, or OpenTofu with encrypted state

- Status: Proposed (decided by the HCP Terraform sign-up check in Week 3)
- Date: 2026-12-02

Terms are explained in the [glossary](../design.md#glossary).

## Context

The Azure infrastructure is defined as code (infrastructure as code, IaC), with separate dev and prod environments. It is deployed from GitHub Actions with OIDC federation: Azure trusts GitHub's identity tokens, so no cloud credentials are stored. Terraform and OpenTofu (an open-source fork of Terraform with the same language) keep a **state** file that records what they created. State must persist between runs, must not live in the public repo in clear text, and must cost €0.

## Options

| Option | State lives in | Cost | Risk |
|---|---|---|---|
| A. Terraform + HCP Terraform free tier (HashiCorp's hosted service) | HCP (remote, locked) | Free up to 500 resources, 1 concurrent run | Sign-up may require a payment card |
| B. OpenTofu, state encrypted with its native state encryption, committed to the private data repo | Private repo | Free | No locking: one apply at a time, enforced with a GitHub Actions `concurrency` group |
| C. Terraform + `azurerm` backend in an Azure Storage account | Azure Blob | A few cents per month; not zero | Breaks the zero-cost rule |

## Decision rule

- If HCP Terraform signs up without a card, choose **A**. It is standard Terraform, which is what the training plan names, and it has locking.
- Otherwise choose **B**. The configuration language (HCL) is the same, so the modules move between A and B unchanged.

C is rejected under the zero-cost rule.

## Consequences

- Modules are written to run unchanged under Terraform and OpenTofu: no features exclusive to either.
- With B, the state encryption key is a GitHub Actions secret, and losing it means re-importing the resources. The key is also stored in a password manager.
