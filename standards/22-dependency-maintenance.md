# STD-22: Dependency maintenance

## Purpose

Keep pins current without surprise changes.

## Levels

Activation level: **1**. The level-1 note records applicability;
operational evidence is required only when its level is activated.

- **1 — first commit:** Choose a forge-appropriate update bot and group changes for review; track EOL of languages, infra and the updater.
- **Later readiness:** 2: verify bot scheduling and restricted credentials. 3: define response times for security/EOL updates.

## Applies to

software: packages/images; infrastructure: providers/charts/OS; docs: tools/themes/assets.

## How checked

Human bot/config review; scheduled dry-run in an isolated environment before claiming it works.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-22, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
