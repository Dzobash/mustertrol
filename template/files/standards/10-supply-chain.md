# STD-10: Supply chain

## Purpose

Know what code and assets are shipped.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Pin tools and dependencies; document licences/provenance and the path for updates. No unaudited host Python bootstrap.
- **Later readiness:** 2: block known vulnerabilities by an ADR-reviewed policy; produce checksums, SBOM and signed provenance. 3: verify promoted artifact evidence.

## Applies to

software: packages/images; infrastructure: providers/charts/images; docs: themes/fonts/assets and generator.

## How checked

Pins/hashed bootstrap lock inspected at L1; SBOM, vulnerability and licence tools before release. Hashes alone do not establish safety.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-10, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
