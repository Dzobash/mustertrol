# STD-07: Layered testing

## Purpose

Match evidence to risk without pretending fakes are reality.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Document unit, integration and manual boundaries; use fakes where reality is unavailable; state unrun checks.
- **Later readiness:** 2: set justified coverage floors and risk-ordered manual cases with run records. 3: validate realistic failure/recovery.

## Applies to

software: logic then I/O; infrastructure: static then disposable then controlled real; docs: source then build then reader checks.

## How checked

Local test runner plus human strategy/run-record review; no coverage target invented by the template.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-07, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
