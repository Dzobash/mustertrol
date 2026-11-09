# STD-15: Policy as code

## Purpose

Make standards check themselves where feasible.

## Levels

Starter status: **active**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** One make check entry point; failures do not become warnings without an ADR. Keep a check inventory with manual boundaries.
- **Later readiness:** 2: enforce higher-level checks before release/deploy. 3: audit exceptions and enforcement drift.

## Applies to

All profiles share the entry point; stacks add checks rather than alternate gates.

## How checked

Gate command, hook/CI command equality, drift checks and meaningful negative tests.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-15, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
