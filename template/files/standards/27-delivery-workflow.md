# STD-27: Delivery workflow

## Purpose

Keep changes reviewable before exposure.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Follow the chosen autonomy and branch/merge workflow; use Conventional Commits and small coherent changes. Review timing is a separate kickoff choice.
- **Later readiness:** 2: use pull requests only with a forge and follow the chosen merge method. 3: audit review records and protections.

## Applies to

All profiles use the same review and publication boundaries.

## How checked

Commit history lint; human verification of the chosen workflow. Advisory files cannot guarantee enforcement.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-27, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
