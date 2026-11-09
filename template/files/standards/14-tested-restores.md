# STD-14: Tested restores

## Purpose

Treat restore evidence as the proof of a backup.

## Levels

Starter status: **available**.

Activation level: **2**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Inventory irreplaceable state and identify whether backup/restore applies.
- **Later readiness:** 2: define RPO/RTO requirements and record a real restore test. 3: repeat on schedule and test loss of the normal control plane.

## Applies to

software: state/data; infrastructure: state files, secrets and forge backups; docs: Git plus non-Git publishing state.

## How checked

Human state inventory; restore run record with exact version, RPO/RTO measurements and untested limits. No backup counts from configuration alone.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-14, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
