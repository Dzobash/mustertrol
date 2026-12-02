# 0039: Scan merge patches and pushed objects

Status: Accepted (owner, 2026-11-28)
Superseded-by: 0040
Amends: 0034, 0037

## Context and evidence

Round 2m reproduces history gaps in the real pinned v1.10.1 scanner: default
Git patches omit merge resolutions, and scanning refs alone misses a pushed
object that is no longer referenced locally. Existing branch pushes skipped
history entirely. This amends ADR 0034 and ADR 0037's history scope; direct
personal scanning, ignore validation and Git isolation remain.

The tagged [history source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/sources/git_history.go)
builds `git log -p -U0` and appends supplied log options. Custom options preserve
patch rendering and traversal together. [Git 2.31's manual](https://git-scm.com/docs/git-log/2.31.0)
documents first-parent merge diffs and positive/negative revision sets.

## Decision

Both tiers use `--full-history --diff-merges=first-parent` for every history
scope. Manual scans add `--all`. The diff option renders merges against their
first parent without restricting traversal to that parent. History findings
also show a validated 12-digit hexadecimal commit ID, never source or messages.
Git 2.31 or newer is required. Unsupported Git/options or unreadable history
stop as NOT RUN; executed findings stop as FAIL.

Every non-deletion pre-push line counts, for branches, tags and other refs.
If any creates a remote ref, scan all local refs plus every pushed local object
ID, with no exclusions. Otherwise scan each pushed ID minus its own remote ID
when that remote object exists locally as a commit; absent remote commits mean
that line's whole ancestry. Keep per-line ranges separate so one line's excluded
ancestry cannot hide another line's new commits. Ref text never enters commands;
only validated full object IDs do. Objects that cannot be walked stop the push.
After history succeeds, the hook still runs `make check`.

Existing-branch history is necessary: rebase, cherry-pick, merge, another clone
or a skipped hook can create commits without the commit hook. File changes in
intermediate commits matter even when the final worktree is clean. Complete
local history is required; no network lookup or fetch is performed.

## Options and costs

1. Chosen: first-parent merge diffs and pushed-ID scopes with one pinned scanner.
   No service fee or dependency change. Branch values can be reported again at
   merges, so a verified false secret may need another ignore fingerprint. Per-line
   ranges may scan shared new commits more than once; they avoid cross-line gaps.
   Exit costs a reviewed adapter and scope change.
2. Separate merge diffs (`-m`). Finds the resolution but can duplicate a finding
   with the same fingerprint, with more patches; rejected.
3. Combined/remerge diffs or first-parent-only walking. Combined output is not
   read by this scanner, remerge reports the wrong path, and restricting the walk
   loses side-branch commits; rejected. Keeping only `--all` loses pushed objects.

Coordinator timings on 901 commits and 150 merges (best of three) were 0.29 s
before, 0.40 s with first-parent diffs and 0.45 s with `-m`. The builder confirmed
the rendering/detection differences with synthetic data and the reused scanner;
the timing benchmark and execution on Git older than 2.31 are NOT RUN here.

## Consequences

No fetch, trust-local-Git flag or personal suppression is introduced. A short
commit ID helps distinguish merge duplicates and locate an ignore fingerprint;
users resolve it to the full commit before writing a secret ignore entry.
Values only in commit messages or annotated tag messages remain outside both
tiers. Unreachable objects not explicitly pushed and reflogs are outside scope.
A passing scan never proves absence of sensitive data.
