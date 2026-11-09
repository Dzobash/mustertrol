# STD-25: Repository security posture

## Purpose

Check protections without inventing a score.

## Levels

Activation level: **2**. The level-1 note records applicability;
operational evidence is required only when its level is activated.

- **1 — first commit:** List applicable repository security controls and their evidence limits.
- **Later readiness:** 2: advisory OpenSSF Scorecard only for public GitHub; use in-tree equivalent checks elsewhere. 3: review exceptions and settings drift.

## Applies to

All profiles inspect protected branches, dependency pins, credentials, releases and ownership.

## How checked

Human L1 checklist. Scorecard is advisory and forge/visibility gated; settings API/live enforcement checks later.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-25, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
