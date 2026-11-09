# STD-08: Change verification

## Purpose

Verify the behavior touched by a change.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Run the smoke set and checks for affected requirement IDs; record what was not tested.
- **Later readiness:** 2: retain reproducible run records per candidate. 3: validate rollback and recovery with operations owners.

## Applies to

software: changed behaviors; infrastructure: changed resources/plan; docs: changed navigation and content.

## How checked

Human change-to-requirement mapping plus smoke command output.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-08, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
