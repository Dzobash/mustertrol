# 0027: Separate four decision kinds

Status: Accepted (owner, 2026-11-09)
Supersedes: 0001, 0005, 0006, 0021, 0023
Superseded-by: 0034

Supersedes: 0001; template-wide portions of 0005, 0006, 0021 and 0023.

## Context

The owner confirmed design/SPEC.md section 0 on 2026-11-09. A public template must not turn its developer’s choices into rules for everyone.

## Decision

Classify decisions as (1) standard for everyone, (2) kickoff choice, (3) private personal preset outside this repository, or (4) mustertrol development policy. Only kinds 1 and 2 ship. Uncertain cases are choices. Choices offer 2–3 options, monetary/operator cost, exit cost and one recommendation; the user decides. Review timing, autonomy and branch/merge workflow are separate choices. No forge is valid: forge controls are not applicable, never passed. Personal answers and development gates never enter fixed consumer files.

## Rejected options

Keeping three content kinds cannot separate personal presets from development rules. Universal owner preferences burden other users. Maintaining the boundary costs classification and review; moving a mistaken rule back to a choice requires a new ADR.

## Consequences

Independent exact-commit review, privacy tiers, attribution and provider allowlisting remain standards. The scheduled scan is a choice. External patterns start from commented generic guidance, not an empty file. Older ADRs remain historical; mustertrol’s own AGENTS.md gates remain binding.
