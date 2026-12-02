# 0005: Review every exact commit locally before push

Status: Accepted
Superseded-by: 0027

## Context

AI error affects private repositories as well as public ones.

## Decision

Before every push require local independent review on the exact commit. One tool uses a fresh session; several use a different allowed provider.

## Rejected options

Review only on PRs publishes before review; private/docs exemptions weaken the boundary.

## Consequences

Fixes need new SHA reviews. Tool count does not equal provider count.
