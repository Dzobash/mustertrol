# STD-16: Build once

## Purpose

Promote reviewed outputs without rebuilding them.

## Levels

Starter status: **available**.

Activation level: **2**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Document which artifacts or plans will be promoted, or why this does not apply.
- **Later readiness:** 2: promote one artifact digest; infrastructure applies the saved reviewed plan without re-planning. 3: verify provenance across environments.

## Applies to

software: immutable binaries/images; infrastructure: plan plus state constraints; docs: one built site bundle.

## How checked

Human artifact-flow review; deploy pipeline/digest or plan checks before deployment.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-16, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
