# STD-06: Regression evidence

## Purpose

Make a fixed fault hard to reintroduce.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** A fix MUST include a check that fails without it, or an ADR explaining why automation is infeasible.
- **Later readiness:** 2: highest-risk faults need integration evidence. 3: production signals protect critical failure modes.

## Applies to

software: tests; infrastructure: policy/plan/alert checks; docs: link/content/build checks.

## How checked

Review requires reproduction and before/after result; privacy tests demonstrate this in mustertrol.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-06, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
