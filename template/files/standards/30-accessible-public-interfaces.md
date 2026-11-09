# STD-30: Accessible public interfaces

## Purpose

Make public output usable and lawful to share.

## Levels

Starter status: **available**.

Activation level: **2**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Record whether there is a public UI and capture content/asset provenance.
- **Later readiness:** 2: public UI accessibility checks and retention/data-protection inventory. 3: exercise critical flows with users.

## Applies to

software: public UI; infrastructure: operator dashboards/docs; docs: rendered content navigation.

## How checked

Human L1 applicability/licence review; axe/pa11y or equivalent measured checks selected per repo at L2.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-30, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
