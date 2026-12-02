# 0037: Scan personal history directly and reserve personal ignore IDs

Status: Accepted (owner, 2026-11-28)
Supersedes: 0035

## Context

Round-2j review M1 reproduced a personal-history false pass: a local mirror
can omit hidden refs and another worktree's detached HEAD. The owner chose
to drop that copy in round 2k. This supersedes ADR 0035's mirror and personal
ignore-file handling; upstream secret behavior and the scanner pin remain.

## Evidence

The builder read v1.10.1's
[ignore parser and matching code](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/detect/detect.go)
and [ignore discovery](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/cmd/root.go).
The parser trims whole lines, skips blank/comment lines, splits on colons and
normalizes path backslashes for three/four fields. Matching compares a global
`file:rule:line` and a full finding fingerprint. Thus history can also honor
a global entry; every effective entry still contains the exact rule ID.
Discovery checks the working/flag directory and source, preferring
`.betterleaksignore` over `.gitleaksignore` within each directory.
The adapter uses a fresh private working directory and inspects both names
at the source and working directory. It also checks the original worktree
before selecting files, including files excluded from the copy.

A real synthetic probe with the existing v1.10.1 binary confirmed that an
entry for another rule leaves a personal finding visible, while the same
entry with its personal rule ID suppresses it upstream. Direct secret and
personal scans both found hidden-ref and detached-worktree commits. No binary
was downloaded, and no real personal-pattern file or local-value provider ran.

## Decision

Scan the repository itself for personal history, using the same history range
as secrets, explicit personal rules, ignored inline allow comments and default
Git configuration isolation. Never pass `--trust-local-git-config`.

Before each personal run, inspect both scanner ignore names. Reject entries
naming the reserved `personal-<category>-<number>` namespace. Report only a
fixed reason, ignore basename and physical line number. Reject nonregular,
symlinked, unreadable or undecodable ignore files; do not block ordinary
secret entries. For ambiguous field counts or field whitespace, conservatively
reject a personal-rule token in any colon-delimited field. Blank/comment lines
remain comments. Do not print the entry or any source values.

Worktree selection still uses the distributable snapshot. Ignore filenames
and contents now remain ordinary files in that snapshot, subject to the same
preflight; no neutral renaming or finding-name mapping is needed.

## Options and costs

1. Chosen: direct history plus namespace validation. No clone or network cost;
   less temporary disk and code. Users cannot suppress personal findings.
   Exit is an adapter/policy change and owner review.
2. Retain the mirror with additional completeness checks. More copying and
   Git edge cases; a subset can still appear complete. Rejected by the owner.
3. Permit personal ignores. Simpler but weakens privacy; rejected by the owner.

## Consequences

The personal run sees the same local history as the secret run, including
commits excluded from upload-pack and other worktree HEADs when the pinned
scanner's Git walk includes them. This does not claim unreachable objects or
reflog coverage. Secret suppressions remain available under their original IDs.
Read-only scans do not remove sensitive history; cleanup remains a separate
owner-authorized action. Real checks use only synthetic scratch repositories.

### Parsing clarification, 2026-11-28

For ordinary three/four-field fingerprints, only the rule field is checked;
a filename that looks like a personal rule is still a filename. Unknown field
counts inspect every field, and rule-field whitespace is handled conservatively.
