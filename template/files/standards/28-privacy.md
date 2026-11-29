# STD-28: Privacy

## Purpose

Keep secret, personal and site data within explicit boundaries.

## Levels

Starter status: **active**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Enforce secret scanning and external personal-pattern scanning; missing fails, empty warns; real site values outside ADR paths block public/warn private.
- **Later readiness:** 2: review completeness and encrypted inventory flows. 3: test sync/recovery of private pattern storage without exposing it.

## Applies to

All profiles include docs, config and binary assets in the privacy surface.

## How checked

Pinned secret scanner plus isolated personal rules and tier-3 heuristics; regression tests and human review for coverage gaps.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-28, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
