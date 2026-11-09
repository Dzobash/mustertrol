# STD-09: Audited risky actions

## Purpose

Constrain writes and make intent reviewable.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** List risky actions and route them through one reviewed entry point with allowlists; no production credentials for agents.
- **Later readiness:** 2: validate arguments and retain redacted audit records. 3: test break-glass paths and credential boundaries.

## Applies to

software: release/data writes; infrastructure: saved reviewed plans, no laptop production apply; docs: publication.

## How checked

Policy review at L1; negative argument/audit tests at L2; live authorization checks at L3.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-09, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
