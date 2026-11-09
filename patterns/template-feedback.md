# Feed improvements back

## When to use

A consumer learns a reusable process rule or fix.

## Approach

Open a template proposal with requirement and evidence; remove project-specific data; test an update round-trip and record release notes.

## When not to use

Do not copy a consumer policy exception into everyone else or overwrite owner ADRs.

## Cost

Maintainer review and variant tests cost time; skipping them distributes regressions.

## Exit cost

Keep explicit migrations and versioned ownership so consumers can defer or fork.

## Limits

Publication is owner-authorized; this build has no forge actions.

This is an option. The owner selects it only through an ADR.
