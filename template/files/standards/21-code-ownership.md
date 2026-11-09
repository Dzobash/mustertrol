# STD-21: Code ownership

## Purpose

Know who must review sensitive changes.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Name ownership roles without inventing people; select the forge-specific CODEOWNERS location/syntax.
- **Later readiness:** 2: validate ownership coverage on the installed forge. 3: enforce reviews when two or more humans can supply them.

## Applies to

All profiles own policy, CI, security-sensitive files and their core outputs.

## How checked

Human role review at L1; live forge ownership/enforcement test at L2/3. A file existing is not proof.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-21, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
