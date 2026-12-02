# 0030: Keep structured logging in the seven-standard v1 starter

Status: Accepted (owner, 2026-11-09, after the round-2e brief was sent)
Supersedes: 0029
Superseded-by: 0032

Supersedes: ADR 0029's six-standard starter count and membership only.
All other v1 scope, creation and interview decisions remain unchanged.

## Context

The owner updated SPEC section 0.6 and brief-2e step 3 during implementation.
ADR 0029 had already been committed; accepted ADRs are never rewritten.

## Decision

Seven standards are active from the first commit: one check command (STD-15),
secret/personal-data scanning (28), ADRs (03), independent review (33), pinned
dependencies and maintained tools (32), honest check results (34), and
structured logging (01). All other standards are available by user ADR.

STD-01 uses OpenTelemetry conventions, fixed messages, values as named
attributes, decisions logged with their reason, records to stdout and no
backend coupling. Every record is one line of key-value pairs, losslessly
representable as JSON; JSON is the form for machine readers, including files
and collectors. Terminal name=value pairs preserve the same record. It applies wherever the repository produces something that
runs. Docs-only records not applicable. The AI sets it up for the chosen
language, documents attributes and wires representative checks into make check.
No fixed logging stack, collector, library or backend is selected.

## Rejected options

Six active standards omit runtime diagnostics. Requiring a logging backend for
documents adds pointless setup. Language-specific logging costs setup and test
time; keeping records backend-neutral limits exit cost when changing collectors.

## Consequences

The catalogue and generated views mark seven active. Fixed AGENTS.md and
KICKOFF.md carry the rule; confirmed answers record runtime applicability.
Assembly samples remain docs-only and explicitly record not applicable; they
are not evidence of real language instrumentation or a live collector.
