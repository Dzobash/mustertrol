# 0059: Bind a merge to one reviewed head and one tested tree

Status: Accepted (owner, 2026-12-03: issue #12; review as the trust anchor and fork refusal, both as recommended)
Supersedes: 0053

Supersedes in stated scope: [ADR 0053](0053-github-ci-and-native-security.md)
(CI's replacement of the merge candidate's subject with
`chore: merge candidate for CI`); its other decisions are retained.

## Context

ADR 0056 makes squash merging the only merge method and requires a pull
request, and GitHub's squash dialog now defaults its subject to the pull
request title. Two gaps remain, both recorded in GitHub issue #12 and settled
by council 1 (A2).

- **CI rewrote the commit it judged.** `.github/workflows/check.yml` amended
  GitHub's merge candidate to give it a Conventional subject, so the gate
  passed a commit whose tree was GitHub's but whose identity nothing else
  could reproduce.
- **A green run says nothing about the candidate that merges now.** The merge
  endpoint binds to a branch name. `main` moves, the head can be force-pushed
  after review, editing the title leaves the head commit unchanged, and the
  "Re-run" button replays the old commit instead of building a new candidate.
  Nothing in GitHub compares a merge with the commit a reviewer read or the
  tree a run judged.

GitHub already provides the pull request requirement, the title check, the
protected branch and the required status checks. The tool only adds the
bindings GitHub does not have.

## Decision

### CI never rewrites the commit under test

`check.yml` keeps GitHub's merge candidate exactly as built. The history lint
reads the two event tips (`TESTED_BASE`, `TESTED_HEAD`) instead of `HEAD`, so
it covers the target history plus the pull request's own commits and never the
generated subject of a merge commit. With no event context, such as a push to
`main` or a local run, it lints the commit it stands on as before.

When the checked-out commit passes the history lint, the lint prints one
record in a fixed form: `tested-base`, `tested-head` and `tested-tree`, the
last from `HEAD^{tree}`. A failed lint or an unborn branch prints none. CI passes the
event's base and head; a local run records the commit it lints as both tips.

### `make merge PR=<n> REVIEWED=<sha>`

Refusals come before the merge, cheap tests first, each with a one-line cause:

1. Both arguments are data: a pull request number and a full commit id. A
   missing, blank or unsendable `GH_TOKEN` refuses before any request.
2. The pull request is open, not merged, not a draft and not conflicting,
   targets `main`, its head is the reviewed commit, and its head repository is
   this repository.
3. The base branch tip is the commit `main` points at now, and GitHub's merge
   candidate from `refs/pull/<n>/merge` is built from that base and `REVIEWED`,
   giving the tested tree without trusting any local merge algorithm. A stale,
   missing or conflicted candidate refuses. If the candidate changes any files
   under `.github/`, `Makefile`, `tools/check.py`, `tools/dev_check.py`,
   `tools/merge_pr.py` or `template/files/tools/`, the tool prints a `NOTICE:`
   listing those paths so the merger confirms the reviewer saw them.
4. Branch commit messages come from the locally fetched reviewed commits
   (`git log <base>..REVIEWED`), never from the pull-request commits API. The
   live title is validated by reusing `tools/pr_title_check.py` (including
   Git's `--format=%s` subject unwrapping for multi-line first paragraphs).
   The Git commands that read merge data run on two launch paths: the
   tool's own Git wrapper (candidate, message, trailer and remote reads) and
   the title reads inside `tools/pr_title_check.py`. Both run with
   `GIT_NO_REPLACE_OBJECTS=1` and `GIT_GRAFT_FILE` pointed at an empty file,
   so neither replacement refs nor the repository's default `info/grafts`
   are read; the wrapper also passes `--no-replace-objects`. Both strip the
   object, ref and directory redirection variables (such as
   `GIT_REPLACE_REF_BASE`, `GIT_OBJECT_DIRECTORY`, `GIT_DIR` and
   `GIT_SHALLOW_FILE`) and the command-line config variables
   (`GIT_CONFIG`, `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_*`,
   `GIT_CONFIG_VALUE_*` and `GIT_CONFIG_PARAMETERS`). They do not isolate
   configuration files: the repository, global and system config, including
   `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_SYSTEM`, are still read, which is how
   `origin` and its URL rewrites resolve. The privacy preflight's repository
   probe is outside this list; it drops every `GIT_*` variable and reads no
   merge data.
5. All eligible successful `check` runs for `REVIEWED` (queried via the
   workflow-specific `check.yml` runs endpoint, accepting `run.path` with or
   without GitHub's `@ref` suffix, on `pull_request`, for this pull request,
   with a successful `check` job) are searched across pages (following `Link`
   headers or full pages up to a bounded page cap) before refusing. Per-run
   failures (such as a `404` on expired logs or a damaged archive) are recorded
   and skipped so a later valid run can still match; if no run matches, the
   refusal names the failed runs. A run qualifies only when its log archive
   (restricted to `ZIP_STORED` and `ZIP_DEFLATED` members, capped cumulatively
   across decompressed members, rejecting corrupted/truncated streams as a
   one-line refusal, and parsed per member) records exactly
   `(base, head, tree)` with no conflicting triple for `head`. Non-log API
   responses are capped at `MAX_RESPONSE`.
6. Strict protection without admin or actor bypass covers `main`, with at least
   one required status check configured: either classic branch protection with
   `required_status_checks.strict: true`, at least one non-empty required
   status check (`contexts` or `checks`), and `enforce_admins.enabled: true`,
   or an active ruleset (`enforcement: "active"`) with
   `strict_required_status_checks_policy: true`, at least one non-empty entry
   in `parameters.required_status_checks`, `bypass_actors: []` (any bypass
   actor — `always`, `pull_request` or `exempt` — or an omitted `bypass_actors`
   field refuses fail-closed) and `current_user_can_bypass` absent or
   `"never"`.
7. The composed message deduplicates `Co-Authored-By` lines with the same case-
   and space-insensitive key verification uses, strips only parsed
   `Co-Authored-By` trailers from LF-split lines in their original trailer
   blocks by matching each candidate raw line span with `git interpret-trailers
   --parse --no-divider` (handling empty unrelated trailers, folded
   space-indented continuations and CRLF line endings without stray trailing
   carriage returns, while leaving body prose — including Unicode line
   separators such as U+2028 and U+0085 — `#` lines inside the trailer block
   and unrelated trailers intact byte for byte), builds the exact stored
   message (`subject`, blank line, `body`) once, and verifies that re-parsing
   that exact string with `git interpret-trailers --parse --no-divider`
   round-trips before any write. Zero trailers is valid, which keeps
   Dependabot work mergeable.
8. The exact stored message built in step 7 holds no skip token: neither the
   five bracketed families GitHub honours (`[skip ci]`, `[ci skip]`,
   `[no ci]`, `[skip actions]` and `[actions skip]`) plus `[skip checks]` (with
   any punctuation or space separators inside brackets, case-insensitive), nor
   the unbracketed `skip-checks:true` / `skip-checks: true` trailer form GitHub
   honours (any `skip[\W_]*checks` key followed by `:` on a line,
   case-insensitive). Prose such as "skip circular imports" is not a token. That
   same stored message then passes the tier 1 and tier 2 secret scan, which
   runs Betterleaks with the message directory as `cwd` and relative target `.`
   (as in [ADR 0043](0043-scan-copy-canary-and-scanner-stop.md)'s message
   scans, so a `TMPDIR` under a path-filtered directory such as `node_modules`
   cannot cause a silent pass) and fails closed when the scanner or the
   personal rules are unavailable.

Because GitHub's merge endpoint binds only `sha` (the head commit) and writes
the explicit `commit_title` and `commit_message` sent in the request — not pull
request state, base branch, or protection — the tool immediately re-reads the
pull request (state open, base ref still `main`, head still `REVIEWED`, live
title unchanged and revalidated), the base tip and strict branch protection
right before sending the `PUT`.

**Race window and what post-merge verification detects vs what remains:** a
concurrent mutation in the narrow interval between those pre-write reads and
GitHub processing the `PUT` cannot be prevented by the client. `enforce_admins`
/ zero-bypass rulesets with at least one required check stop a moved `main`
from merging stale checks while protection holds. After the `PUT` returns a
merged SHA, post-merge verification detects and loudly reports (naming the
merged SHA, though it cannot undo the write):

- **Retarget race or unexpected PR merge state:** re-reading `GET /pulls/{n}`
  confirms `merged` is `true`, `base.ref` is still `main`, and
  `merge_commit_sha` equals the returned SHA.
- **Moved base, non-squash parent, wrong commit content or tree:** re-reading
  `GET /commits/{sha}` confirms the returned commit has exactly one parent
  equal to the tested base tip (`tested-base`, catching a base move even when
  the resulting tree is identical, as well as a non-squash merge), that the
  stored subject (first LF-delimited line) and tree SHA match what was
  verified, and that the parsed `Co-Authored-By` trailers match the branch.

What remains outside client prevention or detection: verification runs after
the write and cannot roll back a commit that already landed on `main` or
another branch (recovery requires owner action, such as ADR 0053 or reverting
on the unintended target); a concurrent protection weakening that was
immediately restored, a retarget to another branch and back before the
post-write PR read, or a concurrent PR metadata title edit after the `PUT`
payload was built (the written commit subject is still checked against the
pre-write validated title) cannot be ruled out by the client.

Then it merges with `sha`, so GitHub itself refuses a head that moved, and runs
the post-merge verification above. On a transport error (including a body-read
timeout or `OSError` while reading an `HTTPError` response such as `503`), a
`5xx` status, an unparseable body, or a `200` response lacking `merged: true`
(whether or not it names a SHA) or lacking a valid commit SHA during the `PUT`,
the tool warns that the merge may have landed and to check `main`. Any failure
after GitHub returns success (including PR verification mismatches, a missing
or non-matching sole parent, missing fields, trailer parse errors or subprocess
`OSError` launch failures) names the merged commit id and reports that
post-merge verification failed after the write — never "nothing was merged".

The message is the pull request title plus ` (#n)` as the subject, then every
reviewed branch commit message in order (with parsed `Co-Authored-By` trailers
removed from their original trailer blocks), then one final paragraph of
distinct `Co-Authored-By` lines, so a repeated trailer is written once and no
credit is lost when GitHub squashes.

### Where the record lives

The record is read from the log of the run itself: `GET
/repos/{o}/{r}/actions/workflows/check.yml/runs?head_sha=<head>` (paginated),
then the run's jobs (paginated), then its log archive, which is unpacked in
memory (accepting only `ZIP_STORED` and `ZIP_DEFLATED` members) and scanned for
the three lines the gate prints. Every line of a downloaded log carries the UTC
stamp GitHub writes in front of it, so each marker is matched with that stamp
and without it. Records are matched by value, because a gate run also assembles
sample repositories and prints their records.

With event tips the gate records them only when the checked-out commit is
GitHub's merge of exactly those two: it reads `HEAD`'s parents and refuses when
they are not `TESTED_BASE` and `TESTED_HEAD` in that order. Without that check
a run could name a base and a head it never tested, and the record would be
worthless precisely where it is trusted.

### What the record proves, and what it cannot

The workflow run and its log are produced by workflow and gate code in the pull
request itself, so a matching record proves only that the reviewed workflow
printed those values on a successful run. It does **not** independently prove
that an unmodified gate ran: a pull request that edits `.github/workflows/check.yml`
or `tools/check.py` to skip checks and print the real `tested-base`,
`tested-head` and `tested-tree` would produce a matching record.

The trust anchor is therefore the **independent review of the exact `REVIEWED`
commit**, including its workflow and gate code; a forged record or weakened
gate in reviewed code is a review failure, not something `make merge` can
detect. Rather than building a second independent gate, `make merge` prints a
`NOTICE:` listing any changed files under `.github/`, `Makefile`,
`tools/check.py`, `tools/dev_check.py`, `tools/merge_pr.py` and
`template/files/tools/` so the human merger confirms the reviewer inspected
them. The owner accepted this choice on 2026-12-03; the rejected alternative,
a second gate that the pull request cannot change, is listed below.

A pull request whose head lives in another repository (a fork) is currently
refused because GitHub can leave `pull_requests` empty on workflow runs for
fork pull requests, so run evidence cannot be matched reliably to the pull
request number. The owner accepted this refusal on 2026-12-03. No manual
fork-merge route is defined; if a fork pull request arrives, the owner decides
how to handle it, and fork support would be a separate issue.

### Reach and the token

`tools/merge_pr.py` is root-only: it is specific to this repository's GitHub
workflow (its `check.yml`, record format and protection), so it is excluded
from the fixed template files even though generated repositories may be
hosted on a forge with their own configuration. The fixed Makefile carries the target anyway and refuses in one line wherever
the tool is not selected, so `make merge` never fails obscurely. `PR` and
`REVIEWED` enter the recipe through `override ... := $(value ...)` and an
exported variable, never as Make expressions.

`GH_TOKEN` is supplied by the owner for one run. It is never printed, never
written to a file, never passed as an argument and never placed in a URL; the
tool reads it from the environment, builds the `Authorization` header itself
and reports transport failures (including archive-fetch `ValueError` errors
that might otherwise quote a signed archive URL) without their cause. Every
subprocess spawned by the tool (git, privacy preflight, scanner version probes
and scanner runs) receives an environment without `GH_TOKEN`, `GITHUB_TOKEN`
or `GIT_TRACE*`. The Git commands that read merge data also run with the
replacement, graft and redirection controls listed in step 4 of the decision
(configuration files are still read). The helpers build their own
environments: the privacy preflight drops every `GIT_*` variable for its
repository probe, and the scanner drops every `GIT_*` variable and sets
`GIT_NO_REPLACE_OBJECTS=1` but no graft file; neither reads merge data. Raw `GH_TOKEN` inputs are never trimmed and are treated
as opaque visible ASCII (`[!-~]+`, so dotted `ghs_` JWT-style tokens are
accepted); any leading, trailing or interior whitespace (spaces, tabs, newlines
or Unicode whitespace such as U+00A0), NUL, other control bytes or non-ASCII
characters refuse without echoing the value before the first request, so it can
never forge a header or make the transport raise an error quoting the header.
Only stdlib HTTP is used, and every refusal is tested through a fake HTTP layer
with no network call.

## Rejected options

- **A second gate the pull request cannot change** (for example one that
  always runs from `main`). It would make the record independent of the
  reviewed code, but it is significant extra work and more parts to maintain
  for a repository whose pull requests come from the owner and agents and are
  reviewed at the exact commit. Exit: add such a gate and read its record.
- **Support fork pull requests now.** GitHub can leave the run's
  `pull_requests` empty for them, so matching needs another lookup; there are
  no fork contributors today. Exit: a separate issue.
- **Upload the record as a workflow artifact.** The idiomatic forge channel,
  but it adds another third-party action to the gate. Pinning it needs the
  dependency maintenance check of AGENTS.md, and artifacts would still need a
  retention decision. Exit: swap the log read for one artifact read.
- **Write the record as a check-run annotation.** It would need `checks:
  write` in the gate, handing a workflow that judges untrusted pull requests a
  forge write it does not need. Exit: add the permission.
- **Put the values in the workflow run name.** The event tips are available
  when the run is created, but the candidate tree is only known after the
  checkout, so the run name cannot carry it.
- **Compare only the base tip and the head.** Cheapest, and it covers a moved
  branch. It leaves the tested tree unverified, which is the one thing a
  reviewer cannot see from a green badge.
- **Recompute the candidate with `git merge-tree --write-tree`.** Local, and
  it leaves the index and worktree alone (it does write a tree object), but it needs Git 2.38 while the documented minimum is 2.36, and a
  local merge algorithm may differ from the forge's. GitHub's own candidate
  ref is authoritative and version-independent. Exit: drop the fetch.
- **Read the values from a commit status description or the squash dialog.**
  GitHub accepts a rewritten message in the dialog, so neither binds the merge
  to the tested tree.

## Consequences

A merge needs a local checkout with `origin`, an installed pinned scanner, the
owner's personal rules file and a fine-grained `GH_TOKEN` scoped to this
repository with exactly what each call needs:

- **Pull requests: read** for pull request reads (`GET /pulls/{n}`).
- **Contents: write** for the merge `PUT` (`PUT /pulls/{n}/merge`), which also
  covers reading the base branch ref (`GET /git/ref/heads/{branch}`) and
  reading the merged commit (`GET /commits/{sha}`).
- **Metadata: read** for effective branch rules (`GET /rules/branches/{branch}`)
  and ruleset lookup (`GET /rulesets/{id}`). Note: GitHub returns
  `bypass_actors` on `GET /rulesets/{id}` only when the token has write access
  to the ruleset (**Administration: write** for repository rulesets); if
  `bypass_actors` is omitted, ruleset verification fails closed.
- **Administration: read** for classic branch protection
  (`GET /branches/{branch}/protection`, including `enforce_admins`).
- **Actions: read** for the workflow run list, the run's jobs and its log
  archive redirect.

A classic token needs the repository `repo` scope, which covers these calls.
Refusals are louder than GitHub's own merge button, and each names its
reason: a stale base, a rewritten head and a weakened protection rule stop the
merge. The live title must pass the full title rule that CI's `pr-title`
check applies, and it must not change between the first read and the
pre-write re-read; an edited title that passes that rule and stays stable
passes. A run qualifies only when it succeeded, has a successful `check` job
and its record matches the current base tip, head and candidate tree, so a
re-run qualifies only when all of that still holds. Each refusal names a
cause, and some also name a remedy (push and wait, or run CI again). When
several runs are examined and none qualifies, the reported cause is one of
the failures found, so it may not describe every run; the exact messages are
defined in `tools/merge_pr.py` and its tests rather than here.

The record expires with the run's logs, so a pull request left green for months
needs a fresh run, which the base check usually demands anyway.

Verification happens after the merge and cannot undo it. A transport error
(including a body-read failure on an `HTTPError` response), `5xx` status or
ambiguous `200` response (lacking `merged: true` or a valid commit SHA) during
the `PUT` warns that the merge may have landed and to check `main`. Any failure
after GitHub returns success (including a PR re-read showing a retargeted base,
unmerged state or mismatched `merge_commit_sha`, a mismatch in the returned
sole parent, subject, tree or trailers, missing response fields, a trailer
parse failure or a subprocess `OSError`) is reported as a loud post-merge
failure naming the merged commit id — never "nothing was merged" — and the
owner recovers through the ADR 0053 precedent for a bad subject on `main` (or
by reverting on an unintended target). Revisit this decision if
GitHub exposes job or step outputs, or the candidate tree, through its API: the
log read becomes unnecessary and the record can move to a first-class channel.

Adding the target to the fixed Makefile, checking `HEAD`'s parents in the
shared `tools/check.py` before recording event tips, and resolving `check.ROOT`
at call time change fixed content, so the template version moves to
`0.1.0-dev.11` with a regenerated lock and example.
