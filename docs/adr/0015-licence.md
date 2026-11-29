# 0015: Choose the source and asset licences

Status: Accepted (owner, 2026-11-29)

## Context

The owner selected the licence for this template's own code and documentation.
New repositories still choose their own licence.

## Decision

Mustertrol's own code and docs are MIT, `Copyright (c) 2026 Dzobash`, the same
terms as the owner's other project. The licence text is [LICENSE](../../LICENSE).

## Rejected options

Apache-2.0, a documentation-specific licence, and leaving the licence unchosen
were rejected. An unchosen licence blocked redistribution.

## Consequences

[LICENSE](../../LICENSE) is the MIT text with that copyright line. Publication
still needs the owner's authorization. This decision does not choose a licence
for repositories created from the template. That recommendation is
[ADR 0048](0048-new-repository-licence.md).
