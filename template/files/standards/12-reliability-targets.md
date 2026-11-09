# STD-12: Reliability targets

## Purpose

Define how reliable the output needs to be.

## Levels

Starter status: **available**.

Activation level: **2**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Record applicability and identify the important user journeys; no invented SLO.
- **Later readiness:** 2: express SLOs as requirements, measure them and define an error budget. 3: use budget policy to govern changes.

## Applies to

software: service journeys; infrastructure: control-plane/restore goals; docs: published access/build availability or justified opt-out.

## How checked

L1 human applicability review; L2 measurement query and alert fixtures; L3 budget review.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-12, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
