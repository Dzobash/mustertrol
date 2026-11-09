# STD-29: Template lifecycle

## Purpose

Carry improvements without overwriting repository decisions.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Record template revision and file ownership; updates are separate reviewed changes with explicit skip paths.
- **Later readiness:** 2: test update/owner-file survival and conflicts per release. 3: track template lag and migrations.

## Applies to

All profiles protect owner ADRs, source, inventories and requirements.

## How checked

Human ownership plan; record template version and answers; no automated update route is shipped.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-29, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
