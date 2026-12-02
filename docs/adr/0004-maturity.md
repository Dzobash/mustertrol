# 0004: Raise maturity explicitly

Status: Accepted
Superseded-by: 0029

## Context

A fresh repository should be useful before production operations exist.

## Decision

Start with level 1; enable level 2 before release/deploy and level 3 before others rely on it.

## Rejected options

Enabling everything initially is too heavy; advisory-only standards hide gaps.

## Consequences

Higher checks may be present but inactive. A raised level must validate its evidence or fail.
