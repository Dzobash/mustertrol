# STD-17: Drift detection

## Purpose

Detect when deployed reality diverges from reviewed intent.

## Levels

Activation level: **2**. The level-1 note records applicability;
operational evidence is required only when its level is activated.

- **1 — first commit:** Identify external state and the owner of drift checks, or record non-applicability.
- **Later readiness:** 2: schedule safe read-only comparisons and route findings. 3: test drift detection and avoid automatic destructive reconciliation.

## Applies to

software: runtime config; infrastructure: plan/diff; docs: deployment/config drift.

## How checked

Human scope review, then scheduled check and injected disposable drift test.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-17, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
