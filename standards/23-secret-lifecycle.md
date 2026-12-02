# STD-23: Secret lifecycle

## Purpose

Use the shortest-lived credentials supported by the real system.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Keep secrets out of git; inventory secret purpose/owner role and planned lifecycle without values.
- **Later readiness:** 2: expiry and rotation runbook for each secret; use OIDC only where installed forge capability is verified. 3: exercise rotation and revocation.

## Applies to

software: build/runtime tokens; infrastructure: state/provider/admin; docs: publishing tokens.

## How checked

Betterleaks secret findings block the level-1 gate. Before operational use, review the lifecycle and run real non-production tests for rotation and any OIDC in use.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-23, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
