# 0017: Keep supplied design material out of distribution

Status: Accepted

## Context

Owner-supplied design references contain contextual identifiers and must remain unchanged.

## Decision

Leave design/ untracked and ignored; scan all tracked and nonignored implementation files. Record this boundary plainly rather than claiming the design references are publication-safe.

## Rejected options

Editing reference files breaks the task; committing them copies owner-specific material.

## Consequences

Any later publication of design/ needs its own owner privacy review. This is a task-scope boundary, not a general privacy bypass.
