# 0035: Keep secret suppressions out of personal scans

Status: Accepted (owner, 2026-11-28)
Supersedes: 0034
Superseded-by: 0037

## Context

Round-2i review L1 found that refusing a repository's scanner ignore file
also prevents users dismissing a false secret finding. The confirmed round-2j
brief replaces only ADR 0034's personal ignore-file refusal. Its pin, isolated
personal rules, limited output and Git configuration isolation remain.

## Decision

The secret run keeps upstream ignore-file behavior. The personal worktree
copy gives root `.betterleaksignore` and `.gitleaksignore` files neutral names,
scans their bytes and maps findings back to their original names. Neither
file can act as personal ignore metadata.

For personal history, create a temporary local mirror without a checkout.
Copy all refs and preserve commit IDs, without hardlinks or copied repository
configuration. Only the file transport is allowed, with ambient Git settings
disabled. Run the pinned scanner on the mirror with its default Git isolation;
never pass `--trust-local-git-config`. No network or source mutation is needed.
Failure to create the view fails closed. Secret history uses the source as before.

## Options and costs

1. Chosen: neutral worktree names and a local history mirror. Extra temporary
   disk and copy time, no service fees or dependency. Exit is an adapter change.
2. Keep refusing ignore files. Less copying, but a false secret finding blocks
   readiness permanently; rejected by the owner.
3. Let personal rules honor the ignore file. Less implementation work, but
   silently suppresses identifiers; rejected by the owner.

## Consequences

A secret false positive can use the pinned scanner's exact-fingerprint ignore
mechanism while personal matches still block. File contents remain covered.
History findings need the same review, and real sensitive history needs a
separately authorized cleanup; an ignore entry does not remove the data.
The builder verified the mirror approach with the existing v1.10.1 binary and
synthetic values before implementing it. No download or alternative design
was used. Offline doubles test control flow; real scratch tests verify behavior.
