# 0013: Keep release evidence portable

Status: Accepted

## Context

Private metadata must not leak through a public signing service.

## Decision

Use the forge registry by default, portable SBOMs and cosign. Private repos avoid public transparency logs. Promote the same digest; infra applies a saved reviewed plan.

## Rejected options

GitHub-only attestations do not cover other forges; public keyless logs leak private metadata.

## Consequences

No release implementation is claimed by this ADR. Signing, licence, vulnerability and provenance evidence are release gates.
