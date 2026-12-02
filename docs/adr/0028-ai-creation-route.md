# 0028: Create repositories from fixed files and an interview

Status: Accepted (owner, 2026-11-09)
Supersedes: 0002, 0011, 0018, 0026
Superseded-by: 0044

Supersedes: 0002 creation route; 0011 update mechanism; 0018; 0026 generator-only future new/update requirements.

## Context

The owner confirmed section 0.5 on 2026-11-09: creation needs git and file access, no generator, engine or container.

## Decision

The AI interviews the user, shows complete answers, then copies fixed files exactly from template/ according to its manifest. It writes tailored README, ADRs, requirements, language checks and selected forge configuration. Record the template version and answers. A Python standard-library test assembles the same selection without AI. Later updates are AI-proposed, reviewed branch changes; an update guide is outside this round.

## Rejected options

Copier adds a runtime and update semantics users do not need; hand-rewriting fixed checks risks drift. Exact copying costs a small manifest and assembly test; exit is ordinary user-owned files and git history.

## Consequences

Copier is absent from v1. Historical ADRs and audit evidence remain. ADR 0026 still governs mustertrol’s development runner, with the owner’s approval gate open. It is never needed for creation and is not shipped as a v1 consumer module.
