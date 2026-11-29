# STD-05: Last known good

## Purpose

Prevent invalid inputs from damaging working state.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** For each write boundary, state validation and the safe behavior when validation fails.
- **Later readiness:** 2: prove invalid input causes no write and preserves the running version. 3: test recovery under partial failure.

## Applies to

software: config/state writes; infrastructure: validate before apply and keep prior artifact; docs: preserve published output on failed builds.

## How checked

Human write-boundary review at L1; negative regression tests at L2.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-05, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
