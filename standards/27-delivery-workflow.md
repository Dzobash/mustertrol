# STD-27: Delivery workflow

## Purpose

Keep changes reviewable before exposure.

## Levels

Activation level: **1**. The level-1 note records applicability;
operational evidence is required only when its level is activated.

- **1 — first commit:** Use typed branches, Conventional Commits, small coherent changes and exact-commit local independent review before every push, any visibility.
- **Later readiness:** 2: draft PRs until ready and squash merge. 3: periodically audit records and protections.

## Applies to

All profiles use the same review and publication boundaries.

## How checked

Commit history lint; human exact-SHA review record and owner publication authorization. A push cannot be safely guaranteed by advisory files.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-27, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
