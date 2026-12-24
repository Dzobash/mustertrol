# Contributing

Read [AGENTS.md](AGENTS.md) and the [ADRs](docs/adr/README.md). The code and
docs are [MIT licensed](LICENSE), per [ADR 0015](docs/adr/0015-licence.md).
Get the owner's explicit authorization before accepting outside contributions
or publishing or redistributing this work.

## Issues

Issues are the project's public memory: what users search for, and what waits
to be done. Open one for:

1. **A bug found in a release**, even if it is fixed the same day: the fix's
   pull request says `Fixes #n`, so users of the released version find the
   cause and a workaround. A bug that was never in a release needs no issue.
2. **An idea or task that is not done right away**, so it is not lost. An idea
   without a planned release gets the label `backlog` and no milestone.
3. **A problem caused by another project** that this project does not work
   around, with the label `upstream`, closed right away as *not planned*: it
   stays findable without promising a fix.

A security problem is never a public issue: report it privately, as
[SECURITY.md](SECURITY.md) says.

An idea that is dropped is closed as *not planned*, with the reason. A
same-day small change (docs, refactoring) needs no issue; the pull request is
enough.

### Milestones

A milestone says what is left in a release.

- Until `0.1.0`, work is grouped in the sequential roadmap milestones that
  end with `Proof & Release 0.1.0`.
- After `0.1.0`, every release has a milestone, a patch release too. Its title
  is the version (for example `0.1.1` or `0.2.0`), so milestones sort with the
  releases they name.
- An issue planned for a release gets that milestone; a `backlog` issue gets
  none. A pull request that finishes a planned issue gets the same milestone.
- An issue that moves to another release moves to that release's milestone.
- Before the release, no issue stays open in its milestone without a recorded
  decision (keep it, move it, or send it to `backlog`). The milestone is
  closed when the release is published ([releasing.md](docs/releasing.md)).

## Branches and pull requests

`main` must always pass its gate, so a release can be tagged from it at any
time.

One issue → one branch → one pull request: a branch starts from an up-to-date
`main`, stays inside its issue's scope, and its pull request targets `main`
only. Task branches are never merged into each other; work found beyond the
issue becomes a note or its own issue.

Use branches such as `feat/short-purpose` or `fix/short-purpose`. Keep one
coherent change per Conventional Commit (`feat:`, `fix:`, `docs:`, `test:`,
`chore:`); use a scope when useful. Every AI commit names its model in a
Co-Authored-By trailer. Link stable requirement IDs. Open small
draft pull requests after the owner authorizes publication.

Squash merges are the only merge method and a pull request is required:
give the pull request a Conventional Commit subject as its title, equal to
the subject of one commit on the branch; the `pr-title` workflow checks
that title against the branch commits. Repository settings default the
squash commit subject to the pull request title and its body to the branch
commit messages, but GitHub still lets the merger edit both fields at merge
time — keep the pull request title as the commit subject and the branch
commit messages as the body
([ADR 0056](docs/adr/0056-squash-only-prs-with-title-check.md)). Never use
the forge's "Update branch": update locally (rebase the task branch, or
`git merge --no-commit origin/main` and a Conventional commit) and give the
new head the review that [AGENTS.md](AGENTS.md#7-review) requires before
pushing. Recover a bad subject on
`main` by the
[ADR 0053](docs/adr/0053-github-ci-and-native-security.md) precedent: with
the owner's approval, rename it with the same tree and parents in a single
force-push, restore the block, and record a dated note.

`make merge PR=<n> REVIEWED=<sha>` is how a pull request is merged
([ADR 0059](docs/adr/0059-head-bound-merge-command.md)) and is the **only**
permitted merge route for a pull request that changes a guarded path
([AGENTS.md](AGENTS.md#scanner-scope-guard)). Run it from a clean checkout
whose `HEAD` equals the freshly fetched `main` tip so the base `Makefile`,
`tools/merge_pr.py` and `tools/scope_guard.py` execute; it refuses otherwise.
It refuses unless the
pull request is open, undraft, not conflicting and targets `main`; its head is
the commit you reviewed; the base branch still points at the commit the run
tested; GitHub's own merge candidate is built from that base and head; a
successful `check` run recorded that base, that head and the tree the merge
produces; `main` has strict protection with at least one required status check
and no admin or ruleset bypass; the live title is still a Conventional subject
of a locally fetched branch commit (using CI's exact subject unwrapping); the
exact stored message round-trips its `Co-Authored-By` trailers, holds no skip
token (`[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]`, `[actions skip]`
and `[skip checks]` in any bracketed spelling, or an unbracketed
`skip-checks: true` / `skip-checks:true` trailer key), and scans clean at tiers
1 and 2. When the pull request changes workflow or gate files, it prints a
`NOTICE:` listing them so you confirm the reviewer checked them. For any
guarded-path change, it runs the base `tools/scope_guard.py` (or, if the target
tip has no guard script, refuses guarded-path pull requests using its own copy
of the path lists) and re-validates the exception live immediately before
merging, so a closed issue, an added `backlog` label, a removed `bug` label on an
issue that covers a frozen scanner path, approvals that no longer cover every
changed guarded path after an edit or deletion, or the loss of every valid
owner `private-report` confirmation for the current head stops the merge even
after a green CI run. Immediately
before merging, it re-reads the pull request, base tip, protection and scope
guard, then
merges that exact commit id with `sha` and verifies both the merged pull
request (`merged: true`, base `main`, `merge_commit_sha`) and the returned
commit (sole parent equal to the tested base tip, subject, tree and the
`Co-Authored-By` lines `git interpret-trailers` parses). Export `GH_TOKEN` (visible ASCII only, with no leading or trailing
whitespace; include **Issues: read** when merging guarded-path pull requests) for one run; the tool never prints, stores, reuses or passes it to
child processes. A pull request whose
head is in another repository (a fork) is currently refused because GitHub can
leave `pull_requests` empty on workflow runs for fork pull requests, so run
evidence cannot be matched; no manual fork-merge route is defined (ADR 0059). A green run from before the base moved
cannot be reused because "Re-run" replays the old commit: push and wait for a
new run.

### Scope guard

Pull requests that change a frozen scanner path or a control-plane path listed
in the [project rules](.agents/project.md#scanner-scope-guard) are checked in CI by the
CI-only `scope-guard` workflow (`.github/workflows/scope-guard.yml`, which
runs `tools/scope_guard.py` from the base branch on `pull_request` types
`opened`, `edited`, `synchronize` and `reopened` with read-only permissions)
and enforced at merge time by `make merge`.

A guarded-path pull request needs one of two live exceptions in its pull
request body:

- `Scope-Exception: #<n>` naming an open issue without `backlog` (and carrying
  `bug` whenever any frozen scanner path changed) where the repository owner's
  current comment(s) on `#<n>` include `Scope-Approved: <path>, <path>` lines
  whose union covers every changed guarded path (exact repository-relative
  paths, no globs; paths in the issue body or other users' comments never
  count, and agents never post approvals).
- `Scope-Exception: private-report` confirmed by an owner comment on the pull
  request containing `Scope-Approved: private-report <head_sha>` for the exact
  current head commit (does not carry over to new commits).

GitHub does not trigger `pull_request` workflows when an issue or comment
changes. After an owner comment or an issue change, **re-run the `scope-guard`
job on the unchanged head** to update the CI status. Remaining owner forge
steps after issue #15 lands (throwaway pull request verification and adding
`scope-guard` to required status checks on `main`) are tracked in the dated
note on [ADR 0056](docs/adr/0056-squash-only-prs-with-title-check.md#scope-guard-note-2026-12-04).

## Ownership

Each task has one named writer at a time, recorded in the issue or its pull
request. A second writer starts only after an explicit transfer, recorded in
the same place; a review is not a transfer.

## Checks and hooks

Run `make check` before a commit. Failed or unavailable gates block readiness
and must be reported; never weaken the gate to make it pass.
Consumer plain hooks live only in template/files/. This checkout ships the
same subject and gate hooks under `.githooks/`; run `make setup` once per
clone (at the checkout's own Git top-level) to install them through
`core.hooksPath`. It refuses to modify an enclosing repository, to replace a
different existing hooks configuration, or to write to a shared repository
config when doing so would change another worktree's effective hooks; in a
repository where `extensions.worktreeConfig` is already enabled, it writes
with `git config --worktree` without enabling the extension itself. Report
installed-hook status.
For the hooks and `make check` to pass, provide the pinned scanner (run
`make scanner`, or put it on `PATH` together with `HISTORY_REAL_SCANNER` set
to its absolute path), have Git 2.45 or newer on the hook's `PATH`, and keep
full Git history (no shallow clone);
`HISTORY_REAL_SCANNER` only supplies the unit-test probes (as an absolute path
to a non-symlink regular executable file), while the other gate stages still
need a discoverable scanner (`.tools/betterleaks/betterleaks` or on `PATH`).
Any skipped unit test prints `NOT RUN`, never prints the final gate `PASS`
(earlier stages still print their own passes), and exits non-zero locally and
in CI.
Never bypass an installed hook. If a fresh clone has none, report that gap.
The current gate uses the pinned upstream Betterleaks release, with its
accepted detection limit documented in the checks and known-issues pages.

## Container work

Use only the [audited rootless runner](docs/how-to/containers.md) for container
work. While bootstrap is open, every pull, build and run needs owner approval.

## Review and authorization

Before **every** push, get an independent local review on the exact commit.
The reviewer's model comes from a different maker than every author. If the
author's maker is the only eligible one available, use a fresh session without
prior chat, and record the reason and route in the review and pull request.
The risk of the change sets the review depth ([AGENTS.md](AGENTS.md#7-review)).
Record executed and unrun checks. Fixes invalidate the previous review SHA.
Follow the [review-finding triage rule](.agents/project.md#review-finding-triage): only
findings introduced by or inside the current issue's scope, high-severity
findings or silent passes block; other findings become issues, and security
findings go through [SECURITY.md](SECURITY.md).
Changes to the public GitHub repository, including pushes and releases,
require the owner's authorization.

## Documentation

Documentation follows [Diátaxis](docs/explanation/architecture.md). New rules
have one home; decisions change through superseding ADRs. Improvements learned
in consumers become template proposals and later reviewed branch changes.
No automated update route is shipped.

## Versioning and releases

The template version follows [SemVer 2.0.0](https://semver.org)
([ADR 0055](docs/adr/0055-semver-template-version.md)): unreleased work on
`main` carries pre-release versions (`0.y.z-dev.<n>`), a release is `0.y.z`,
and every change to locked fixed files or their selection bumps the
pre-release counter. User-visible changes get an entry under **Unreleased**
in [CHANGELOG.md](CHANGELOG.md).

A release is cut in a release pull request with a dated changelog, marked
with the Git tag `v<0.y.z>` on the verified `main` commit, published with the
owner's authorization, and its milestone is closed afterwards; the numbered
checklist is in [releasing.md](docs/releasing.md).
