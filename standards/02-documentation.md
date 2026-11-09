# STD-02: Documentation

## Purpose

Make learning, operating and reasoning easy to find.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Keep plain Markdown in Diátaxis groups; add a text diagram when it explains a flow.
- **Later readiness:** 2: Add deployable runbooks, architecture, inventory and change procedures. 3: exercise them with another operator.

## Applies to

software: build/run guide; infrastructure: operating procedures; docs: navigation and content maintenance.

## How checked

Formatting and local link targets automatically; document usefulness and diagram applicability reviewed by a human.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-02, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
