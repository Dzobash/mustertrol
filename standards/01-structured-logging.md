# STD-01: Structured logging

## Purpose

Understand decisions without coupling to a backend.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Declare whether this repo emits operational logs; document fixed messages and named attributes if it does.
- **Later readiness:** 2: Check the attribute reference against emitted keys and OTel conventions. 3: verify collector behavior and retention.

## Applies to

software: stdout structured records; infrastructure: change/audit records; docs: build logs or an applicability ADR.

## How checked

Human log-contract review at L1; attribute schema/fixture tests at L2; collector smoke at L3.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-01, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
