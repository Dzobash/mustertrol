# 0011: Review template updates as changes

Status: Superseded in stated scope by 0028 (update mechanism); other decisions retained

## Context

Consumers own their decisions and source even when the template evolves.

## Decision

Use tagged Copier updates on a clean branch; protect owner files with an explicit skip list; review merged template files and conflicts.

## Rejected options

Regenerate-and-overwrite loses owner decisions; never updating accumulates stale checks.

## Consequences

Test owner-file survival and conflicts before shipping updates. Record template revision. No executable template tasks by default. Sources: https://copier.readthedocs.io/en/stable/configuring/ and https://copier.readthedocs.io/en/stable/updating/ (checked during round 2).
