# 0006: Fail closed for missing personal patterns

Status: Accepted
Superseded-by: 0027, 0034

## Context

Personal data is machine-specific and must never enter a template or AI context.

## Decision

Only the scanner reads a literal-pattern file outside every repository. Missing fails. privacy-init creates an empty file without overwriting. Empty warns every run.

## Rejected options

Warn-only missing files silently remove protection; committed patterns disclose the data.

## Consequences

Owner stores the canonical file in a private AI-excluded repo excluded from its own tier-2 scan, and syncs an external copy. Agents never read it.
