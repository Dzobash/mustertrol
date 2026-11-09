# STD-18: Pinned tooling

## Purpose

Run reproducible checks across machines.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Pin tool versions in mise.toml; fail loudly when a required tool is unavailable.
- **Later readiness:** 2: verify lockfiles, checksums and reproducible outputs. 3: periodically test clean-machine bootstrap.

## Applies to

software: language tools; infrastructure: validators/providers; docs: generator and link/style tools.

## How checked

Exact scanner version check; human review of pins; broad tool drift automation is project-specific.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-18, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
