# STD-13: Alerts as code

## Purpose

Make alerts actionable and traceable.

## Levels

Starter status: **available**.

Activation level: **2**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Record whether the repository owns operational alerts.
- **Later readiness:** 2: each alert names a requirement and runbook; keep rules in version control. 3: exercise notification and runbook.

## Applies to

software: service alerts; infrastructure: platform alerts; docs: publishing health or an applicability ADR.

## How checked

Human applicability review; rule lint/fixtures and link checks before deployment; live notification test later.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-13, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
