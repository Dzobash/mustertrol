# STD-19: Threat model

## Purpose

State the trust boundaries before relying on them.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Keep a lightweight asset/threat/mitigation/residual-risk table. Update decisions through ADRs.
- **Later readiness:** 2: verify critical credential and data boundaries. 3: review model after incidents and major trust changes.

## Applies to

software: input/state boundaries; infrastructure: control/credential/network boundaries; docs: content/build/publishing.

## How checked

Human threat-model review; automated negative boundary tests where possible.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-19, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
