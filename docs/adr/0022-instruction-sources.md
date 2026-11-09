# 0022: Keep rules only in AGENTS.md

Status: Accepted

## Context

Tool-specific rules and automatic memory drift. Tools read each other's files.

## Decision

AGENTS.md is the only rule source. Generate imports only where needed, otherwise
use native AGENTS.md discovery. Disable automatic memory per project where
supported; owner opt-in needs an ADR. Check tool instruction files for drift.
Never write personal/global instructions as part of a generated repository.
Show any separately proposed global changes to the owner first.

Claude project settings set autoMemoryEnabled to false; GEMINI.md and CLAUDE.md
contain only @AGENTS.md. Remaining chosen-tool adapters are a later milestone
and must recheck the source table against current docs before generation.

## Rejected options

Duplicated rules per tool; memory as a second rule store; changing global files.

## Consequences

No file can prevent an unauthorised person or tool receiving a clone. Credentials
and data distribution remain the boundary. Grok reads Claude files; OpenCode
can fall back to global Claude rules; Antigravity reads .agents/ rules.

Source checked 2026-11-09:
[Claude memory](https://code.claude.com/docs/en/memory), sections AGENTS.md,
imports and Enable or disable auto memory. Current docs explicitly show the
project setting `"autoMemoryEnabled": false`.

Gemini import syntax was also rechecked on 2026-11-09 against
[the official context-file documentation](https://geminicli.com/docs/cli/gemini-md/).
The thin GEMINI.md uses only the documented @file import.
