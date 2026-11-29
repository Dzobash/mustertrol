# 0019: Choose the disclosure route

Status: Accepted (owner, 2026-11-29)

## Context

This template needs a private route for security reports. The owner chose the
forge's private vulnerability reporting. Nothing is published yet.

## Decision

Do not open public issues for security problems. Report them privately through
<https://github.com/Dzobash/mustertrol/security/advisories/new>.
Private reporting must be turned on in the GitHub settings when the repository
is created. You will get an answer within a week, on a best-effort basis.
Only the latest release receives fixes.

## Rejected options

A dedicated personal address was not chosen. Leaving the page without a route
gave reporters no destination. Publishing without the owner's authorization
remains rejected.

## Consequences

[SECURITY.md](../../SECURITY.md) states this route and keeps the privacy and
credential lines. The GitHub setting is off until the repository is created.
New repositories still choose their own contact
([ADR 0048](0048-new-repository-licence.md)).
