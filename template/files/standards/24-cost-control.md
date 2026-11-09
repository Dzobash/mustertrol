# STD-24: Cost control

## Purpose

Prevent unexpected spend and hidden operating burden.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Record a budget decision, including no spend when appropriate.
- **Later readiness:** 2: alert before exceeding a budget; include retention and egress. 3: review actuals and exercise alerts.

## Applies to

software: hosting/build; infrastructure: resources/storage; docs: site/build/domain, including operator time.

## How checked

Human budget ADR at L1; alert fixture and bill/export review at L2/3.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-24, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
