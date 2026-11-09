# STD-20: Incident process

## Purpose

Recover without blame and convert learning into work.

## Levels

Starter status: **available**.

Activation level: **2**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** State whether this repository has an operational incident responsibility.
- **Later readiness:** 2: define severity, roles, communication and blameless review; actions become issues. 3: exercise and improve the process.

## Applies to

software: service incident; infrastructure: platform incident; docs: publishing/outage responsibility or opt-out.

## How checked

Human applicability and process review; exercise records and issue links later.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-20, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
