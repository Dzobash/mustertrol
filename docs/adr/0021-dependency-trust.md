# 0021: Apply risk-scaled dependency trust

Status: Accepted
Superseded-by: 0027

## Context

The owner revised the supply-chain requirements after round 2. Integrity alone
does not establish maintenance, security or provenance. A forge bot can stop.

## Decision

STD-32 records always, never and risk-scaled judgement. Direct dependencies need
source-backed maintenance review before recommendation or update; transitive
dependencies need automated lockfile scans. Archived/deprecated is rejected;
other flags go to the owner in an ADR. No fixed age threshold applies.
Prefer locally built isolated containers for host tools, then signed distro
packages, then signed upstream releases. A scheduled local scan is baseline.

## Rejected options

Hashes as proof of trust; blanket dependency minimisation; forge-only scanning;
installing Python tool environments on the host.

## Consequences

Scan tools, runtimes and images receive the same review. Missing evidence stays
NOT RUN. Existing round-2 toolchain must be reworked before it is approved for
new generation. This ADR does not retroactively certify its existing pins.
