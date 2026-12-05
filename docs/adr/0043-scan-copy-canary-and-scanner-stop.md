# 0043: Refuse a tier-1 pass when the scan copy is unread

Status: Accepted (owner, 2026-11-29)

## Context

[ADR 0042](0042-close-text-scan-skip-paths.md) leaves class (b) name rules in
place. Those rules also match the temporary directory that holds a directory
scan. When `TMPDIR` sits under a filtered path, such as `node_modules/` or
`venv/lib/`, Betterleaks v1.10.1 skips every absolute path, returns no findings
and exit 0. Tier 1 then printed PASS without reading the scan copy. Message
scans use a relative target and are not affected. Tier 2 and history scans are
unchanged by the decision below.

A check that compares `TMPDIR` with the class (b) rules would copy those rules
into this repository. They are version-bound and would miss a scanner that
reads nothing for some other reason.

## Decision: one tier-1 canary

On tier 1 of a worktree file scan, write one file at the scan-copy root after
the inputs are copied and before ignore translation. Its name is `scan-canary-`
plus 24 random hexadecimal characters plus `.txt`. It is unpadded. Its body is
a `ghp_` token made at run time, plus a newline. It is not one of the copied
inputs, so it is not in the padding set, the renamed-path map or the generated
ignore file.

After the scanner returns, the report must contain exactly one `github-pat`
finding at that path. If it does not, stop with exactly
`tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)` and a
failing exit. Remove every finding at the canary path before anything is
printed. The token never reaches the output. A report that cannot be parsed
is still reported as a scanner failure, not as this NOT RUN.

## Decision: scanner work stops here

After this round, scanner work stops. New scanner findings go to known issues
unless they are high severity or let a whole tier report PASS without scanning
(a silent PASS).

## Options

1. Chosen: one runtime canary on tier 1 of the worktree file scan, and a stop
   on further scanner changes except the two cases above. No new dependency.
   The canary is local and is removed with the temporary directory. Exit is a
   new adapter review if the pinned scanner stops reporting `github-pat` on
   that token shape.
2. Match `TMPDIR` against class (b) rules. Fragile, and it does not catch a
   scanner that reads nothing for another reason. Rejected.
3. Keep fixing every new scanner finding in code. Rejected by the stop above.

[Round-2q validation](../reference/round-2q-validation.md) records the runs.
Container approvals, Proposed licences and publication boundaries remain
unchanged.

## Consequences note (2026-12-04, GitHub issues #14 and #15)

The line above stating that new scanner findings "go to known issues" reflects
the pre-roadmap workflow. Since GitHub issue #14, new non-security scanner
findings are tracked as public GitHub issues (with `backlog` issues listed in
[known issues](../reference/known-issues.md) while open), and security findings
go through private reporting ([SECURITY.md](../../SECURITY.md)), never public
issues. GitHub issue #15 enforces the scanner stop in `AGENTS.md`,
`tools/scope_guard.py`, `.github/workflows/scope-guard.yml` and `make merge`.
