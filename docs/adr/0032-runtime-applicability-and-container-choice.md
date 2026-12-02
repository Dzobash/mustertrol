# 0032: Follow runtime output and omit the unused container answer

Status: Accepted (owner round-2f brief, 2026-11-10)
Supersedes: 0030

Supersedes: ADR 0030's docs-only wording for logging applicability only.
The seven starter standards and all other decisions remain unchanged.

## Context

Round-2e review H4 found that an infrastructure repository with nothing that
runs could not honestly mark logging not applicable. H5 found a required
container-engine answer even though version 1 ships no container module.

## Decision

Logging is required whenever output runs, for every profile. Any profile may
record it as not applicable when nothing runs. Recommend `container_engine:
none` in version 1; omitted answers take that recommendation. Explicit engine
answers are still validated, recorded choices, never execution permission.

## Rejected options

Requiring runtime logging for static outputs adds no diagnostics. Recommending
an unused engine adds setup cost. Keeping engine selection optional costs no
migration now; adding a runner later needs its own choice and reviewed change.

## Consequences

Tests exercise all profiles and both runtime states, missing/invalid engine
answers, and a runnable sample with required logging. Privacy tests load the
fixed consumer tool; check tests and assembled gates exercise the consumer
check. The original development gate and its missing-pattern refusal remain.
No container runner code or accepted ADR body changes.
