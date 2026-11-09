# STD-26: Game days

## Purpose

Prove runbooks under deliberate safe failure.

## Levels

Activation level: **3**. The level-1 note records applicability;
operational evidence is required only when its level is activated.

- **1 — first commit:** Identify whether there is a deployed system and who may authorize exercises.
- **Later readiness:** 2: propose isolated failure scenarios and abort conditions. 3: exercise runbooks in test, record findings and follow-up issues.

## Applies to

software: service failure; infrastructure: restore/control-plane loss; docs: broken build/publishing path.

## How checked

Human applicability at L1; authorized test-environment records at L3. Never run against production by default.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-26, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
