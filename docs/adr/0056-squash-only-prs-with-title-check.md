# 0056: Require pull requests and squash-only merges with a title check

Status: Accepted (owner, 2026-12-02: GitHub issue #11). The settings below are
not yet applied: the owner applies them, verifies them with the recorded API
reads, and appends the result as a dated note here.

Supersedes in stated scope: [ADR 0053](0053-github-ci-and-native-security.md)
(merge-method policy and the branch-protection follow-up; dated notes mark
lines 52, 69–71 and 186–190 there). The CI, CodeQL, Dependabot and scanner
decisions of ADR 0053 are retained.

## Context

ADR 0053 left the merge method at GitHub's defaults and kept branch
protection as the owner's separate follow-up: merge commits, squash and
rebase are all allowed, no pull request is required, and `check` is the only
required run. History on `main` mixes merge commits with squash subjects, and
a push that passed `check` reaches `main` without a reviewed pull request.

The squash dialog already defaults its commit title to the pull request
title, but nothing binds the title to the branch's own commits: a hand-typed
subject becomes a new Conventional subject on `main`, and the history check
cannot tell it from the reviewed change it hides. mustertrol's own checkout
also installs no hooks and has no `make setup`, so CORE-001's hook parity
exists only in generated repositories (council 1 A2 and the hook part of A7,
recorded in GitHub issue #11).

## Decision

### Repository settings (owner applies)

1. **Squash merging only.** `allow_squash_merge` on; `allow_merge_commit` and
   `allow_rebase_merge` off. The squash commit title defaults to the pull
   request title (`squash_merge_commit_title: PR_TITLE`) and the message body
   to the branch commit messages
   (`squash_merge_commit_message: COMMIT_MESSAGES`).
2. **A pull request is required** before merging, with 0 required approvals
   while there is one maintainer (the owner). A second maintainer raises the
   count; record that change as a dated note here.
3. **Required, strict checks.** The `check` workflow's run and the `pr-title`
   workflow's run (`pr-title / check`) are required, and the branch must be
   up to date before merging. The scope-guard check joins the required list
   when it lands.
4. **Admins, force-pushes, branch deletion.** Administrators are included;
   force pushes to and deletion of `main` stay blocked; merged head branches
   are deleted automatically (`delete_branch_on_merge`).
5. **Wiki and Projects stay disabled.** Their use, if the owner ever enables
   them, is recorded here as a dated note.

### Title check (CI-only)

`.github/workflows/pr-title.yml` runs on `pull_request` types `opened`,
`edited`, `synchronize` and `reopened`, in its own concurrency group
(`pr-title-<ref>`, cancelling older runs) and with `permissions:
contents: read`. The event's title, head and base reach the step through
`env`, never a shell; `tools/pr_title_check.py` fails unless the title is a
Conventional Commit subject and equals the subject of one commit on the
branch (`base..head`). The check is CI-only: the forge event context does not
exist locally, so CORE-001's single gate is unchanged and the inventory in
[checks.md](../reference/checks.md) gains no local stage.

The single action is `actions/checkout` pinned to the SHA already recorded in
ADR 0053, full history, `persist-credentials: false`.

### Owner verification

The owner applies the settings above (classic branch protection or a
ruleset) and appends the outputs of these reads as a dated note here:

    gh api repos/Dzobash/mustertrol --jq '{allow_squash_merge, squash_merge_commit_title, squash_merge_commit_message, allow_merge_commit, allow_rebase_merge, delete_branch_on_merge, has_wiki, has_projects}'
    gh api repos/Dzobash/mustertrol/branches/main/protection
    gh api repos/Dzobash/mustertrol/rulesets

### Local hooks and the two contributing rules

`make setup` runs the root-only `tools/setup_hooks.py`: it installs the
shipped hooks (`.githooks/commit-msg`, `pre-commit`, `pre-push`) through
`git config --local core.hooksPath .githooks` and refuses to replace a
different existing configuration — a `core.hooksPath` set in any scope, or
real hooks in the default hooks directory. The root `pre-push` runs the
push-time scan plus `make check`, because the consumer
`tools/check.py --pre-push` refuses this checkout's maintenance
`project.json` by design; `commit-msg` matches the template's shipped hook
byte for byte. Both gate hooks first drop git's hook-plumbing variables
(`GIT_DIR`, `GIT_INDEX_FILE`, the author and committer overrides, the push
quarantine): the development gate spawns its own Git queries and test
fixtures, which must discover the repository exactly as a manual
`make check` does — the consumer template needs no scrub because its gate
never runs the regression suite.

CONTRIBUTING states two rules:

- Never use the forge's "Update branch". Update locally instead — rebase the
  task branch, or `git merge --no-commit origin/main` and a Conventional
  commit — and give the new head a short focused review before pushing.
- Recover a bad subject on `main` by the ADR 0053 precedent: with the owner's
  approval, rename it with the same tree and parents in a single force-push,
  restore the force-push block, and record a dated note.

## Rejected options

- **Merge commits with a hand-edited subject** (ADR 0053's route): every
  merge needs a Conventional rewrite of GitHub's default subject, and merge
  subjects still mix with branch subjects in history. Exit: switch the merge
  method back in settings.
- **Rebase merging:** preserves each subject without binding the pull request
  title to the branch, and the multi-subject merge keeps the title gate
  meaningless. Exit: switch the method in settings.
- **The pull request description as the squash body** (council 1 rejected):
  the branch commit messages keep each change's own reasons and trailers;
  the description duplicates or drifts from them. Exit: choose the other
  dialog default.
- **A local title check in `make check`:** the local gate has no forge event
  and must stay one fail-closed gate (CORE-001); CI owns the forge context.
- **Copying the hooks into the default hooks directory:** the copies drift
  from the shipped tree and silently shadow an existing configuration;
  `core.hooksPath` plus the refusal keeps the install auditable.

## Consequences

Every merge produces one commit whose subject a branch commit already had
and whose body preserves the branch's own messages and trailers. Editing a
title reruns the check (`edited`), so a merged title always passed against
the branch it merged. Fork pull requests get the title check without secrets;
CodeQL still analyses their code on `main` after merge (ADR 0053). Dependabot
pull requests pass only while their title equals their bump commit's subject.
The pre-push hook runs the full development gate, so pushes take the gate's
time; the owner applies the settings and owns the verification record. A
superseded note stays on ADR 0053 for every future reader of its merge and
protection sections.
