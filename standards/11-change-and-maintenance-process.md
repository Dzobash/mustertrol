# STD-11: Change and maintenance process

## Purpose

Keep known problems and delivered changes visible.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Track bug/backlog/upstream issue types, known issues and an Unreleased changelog; separate core logic from I/O. Upstream workarounds need a tested ADR exception with owner and removal condition.
- **Later readiness:** 2: apply SemVer to released software/modules; infrastructure changelog describes system changes. 3: maintain support/EOL policy.

## Applies to

software: API/version behavior; infrastructure: system changes, module SemVer; docs: content change log where meaningful.

## How checked

History/Conventional Commit check plus human issue/changelog and architecture review. Forge issue automation comes later.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-11, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
