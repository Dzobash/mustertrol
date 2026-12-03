# 0056: Require pull requests and squash-only merges with a title check

Status: Accepted (owner, 2026-12-02: GitHub issue #11; settings applied and verified 2026-12-03)
Supersedes: 0053

The settings below are applied: the owner verified them with the recorded
API reads, and the result is appended as a dated note at the end of this ADR.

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
   `allow_rebase_merge` off. Repository settings set GitHub's squash dialog
   **defaults** to the pull request title
   (`squash_merge_commit_title: PR_TITLE`) and the branch commit messages
   (`squash_merge_commit_message: COMMIT_MESSAGES`). Because GitHub still lets
   the merger edit the generated squash subject and body before confirming,
   the merger must keep the pull request title as the commit subject and the
   branch commit messages as the body.
2. **A pull request is required** before merging, with 0 required approvals
   while there is one maintainer (the owner). A second maintainer raises the
   count; record that change as a dated note here.
3. **Required, strict checks.** Two distinct status-check contexts from the
   GitHub Actions app are required, and the branch must be up to date before
   merging:
   - `check` (from `.github/workflows/check.yml`, job `check`)
   - `pr-title` (from `.github/workflows/pr-title.yml`, explicit job
     `name: pr-title`)
   The scope-guard check joins the required list when it lands.
4. **Admins, force-pushes, branch deletion.** Administrators are included
   (no bypass actors); non-fast-forward updates (force pushes) to and deletion
   of `main` stay blocked; merged head branches are deleted automatically
   (`delete_branch_on_merge`).
5. **Wiki and Projects stay disabled.** Their use, if the owner ever enables
   them, is recorded here as a dated note.

### Title check (CI-only)

`.github/workflows/pr-title.yml` runs on `pull_request` types `opened`,
`edited`, `synchronize` and `reopened`, in its own concurrency group
(`pr-title-<ref>`, cancelling older runs) and with `permissions:
contents: read`. Its job sets explicit `name: pr-title` so its required
status-check context (`pr-title`) never collides with `check.yml`'s `check`
context. The event's title, head and base reach the step through `env`, never
a shell; `tools/pr_title_check.py` reads branch commit subjects with
NUL-delimited Git output (`git log -z --format=%s`), rejects any C0/C1
control character, DEL or Unicode line/paragraph separator (such as U+2028,
U+2029, U+0085, tab or CR) in the title, and fails unless the title is a
Conventional Commit subject equal to the exact subject of one commit on the
branch (`base..head`). The check is CI-only: the forge event context does not
exist locally, so CORE-001's single gate is unchanged and the inventory in
[checks.md](../reference/checks.md) gains no local stage.

The single action is `actions/checkout` pinned to the SHA already recorded in
ADR 0053, full history, `persist-credentials: false`.

### Owner verification

The owner applies the settings above (classic branch protection or a
ruleset), runs these API reads, and appends the verified values as a dated
note here:

    gh api repos/Dzobash/mustertrol --jq '{allow_squash_merge, squash_merge_commit_title, squash_merge_commit_message, allow_merge_commit, allow_rebase_merge, delete_branch_on_merge, has_wiki, has_projects}'
    gh api repos/Dzobash/mustertrol/branches/main/protection
    gh api repos/Dzobash/mustertrol/rules/branches/main
    gh api repos/Dzobash/mustertrol/rulesets
    gh api repos/Dzobash/mustertrol/rulesets/<id>

Run `gh api repos/Dzobash/mustertrol/rulesets/<id>` for each applicable
ruleset returned by the list read (the list endpoint omits the full `rules`
and `bypass_actors` arrays; `rules/branches/main` shows the effective rules
applied to `main`). In the dated verification note, record every one of:

- repository merge and feature flags (`allow_squash_merge`,
  `squash_merge_commit_title`, `squash_merge_commit_message`,
  `allow_merge_commit`, `allow_rebase_merge`, `delete_branch_on_merge`,
  `has_wiki`, `has_projects`);
- required status-check contexts (`check` and `pr-title`, plus their GitHub
  Actions app source) and strictness (up-to-date branch required);
- pull request requirement and required approving review count (`0` while
  there is one maintainer);
- bypass actors (from each ruleset detail read, or `enforce_admins` under
  classic branch protection);
- non-fast-forward (force-push) block on `main`;
- branch deletion block on `main`.

### Local hooks and the contributing rules

`make setup` runs the root-only `tools/setup_hooks.py`: it installs the
shipped hooks (`.githooks/commit-msg`, `pre-commit`, `pre-push`) through
`core.hooksPath = .githooks`. Before querying, writing or verifying
configuration, it clears inherited repository-routing variables
(`git rev-parse --local-env-vars`, including `GIT_DIR` and `GIT_COMMON_DIR`)
and config overrides that either apply only to `git config` (`GIT_CONFIG`) or
inject transient command-scoped values (`GIT_CONFIG_PARAMETERS`,
`GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_*`, `GIT_CONFIG_VALUE_*`), so its config
query, write and hook-path verification all run under the same environment Git
itself will use. Before any `git config` call or configuration write, it
verifies each shipped hook is a non-empty regular file executable by the
current user (`os.access(..., os.X_OK)`) and verifies via
`git rev-parse --show-toplevel` that the target checkout directory (holding
`.githooks/` and `tools/setup_hooks.py`) is the Git repository top-level
itself, refusing without modifying any enclosing repository's config if the
files were unpacked inside another repository. It reads effective
`core.hooksPath` losslessly (`git config -z --get core.hooksPath`) for refusal
diagnostics, distinguishes an explicit empty value from an absent key, and
reports success — both when already installed and after installing — only after
verifying via `git rev-parse --git-path hooks/<name>` for every shipped hook
that the path Git actually resolves exists through the OS filesystem without
collapsing missing parent components (for example refusing
`missing/../.githooks`) and refers to the exact same regular, executable file
as `.githooks/<name>`. It refuses to replace any different existing
configuration — including a global/local `core.hooksPath`, an empty value, a
path with missing parent components or trailing spaces, or real hooks in the
default hooks directory. For repositories with linked worktrees, it checks
whether `extensions.worktreeConfig` is already enabled directly in repository
config (never enabling the extension itself): when already enabled and
accepted by Git, it writes `core.hooksPath` with `git config --worktree` so
the shared repository config and sibling worktrees stay untouched; otherwise,
it inspects all sibling worktrees via `git worktree list --porcelain -z` and
refuses any shared `--local` write that would change the exact hook invocation
path Git reports for another worktree (`git -C <wt> rev-parse --git-path hooks`
and `hooks/<name>`, even when both paths resolve to the same inode) or when a
bare or unavailable/prunable worktree shares the repository config. The root
`pre-push` runs the push-time scan plus `make check`, because the consumer
`tools/check.py --pre-push` refuses this checkout's maintenance `project.json`
by design; `commit-msg` matches the template's shipped hook byte for byte.

Both gate hooks clear Git's full repository-local variable set
(`git rev-parse --local-env-vars`, including `GIT_COMMON_DIR`, `GIT_DIR` and
`GIT_WORK_TREE`) plus routing and hook overrides (`GIT_NAMESPACE`,
`GIT_INTERNAL_SUPER_PREFIX`, quarantine, author/committer/editor/pager), with
one deliberate exception in `pre-commit`: `pre-commit` preserves
`GIT_INDEX_FILE` so `tools/strip_metadata.py` checks Git's temporary
candidate index (for example during `git commit --only`). `tools/dev_check.py`
preserves `GIT_INDEX_FILE` for the checkout's own staged metadata check and
then clears the full repository-local variable set — including
`GIT_INDEX_FILE` and `GIT_COMMON_DIR` — and isolates global/system Git config
before launching `tools/template_samples.py` and the `unittest` suite
(`make test` runs through `tools/dev_check.py --test`). At the test fixture
boundary, every Git-invoking test module imports `tests/git_isolation.py`,
scrubs `os.environ` at module import (`isolate_process_git_env()`), and builds
custom fixture environments through `fixture_env()` (delegating to
`dev_check.fixture_env()`), enforced by a guard test across `tests/*.py`. As a
result, fixture repositories stay isolated from any enclosing checkout or
linked worktree regardless of whether the suite starts via `make check`,
`make test`, or plain `python3 -m unittest` (top-level `discover -s tests`,
dotted module target, or file path). The consumer template needs no fixture
scrub because its gate never runs the regression suite.

CONTRIBUTING states the merge and recovery rules:

- Keep the squash dialog's defaults unedited at merge time: the pull request
  title stays as the squash commit subject and the branch commit messages
  stay as the body.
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

Editing a pull request title reruns the `pr-title` check (`edited`), so the
title is validated against the branch's commits before merge. With the
squash dialog defaults kept unedited, each merge produces one commit whose
subject a branch commit already had and whose body preserves the branch's own
messages and trailers. Fork pull requests get the title check without
secrets; CodeQL still analyses their code on `main` after merge (ADR 0053).
Dependabot pull requests pass only while their title equals their bump
commit's subject. The pre-push hook runs the full development gate, so pushes
take the gate's time; the owner applies the settings and owns the
verification record. A superseded note stays on ADR 0053 for every future
reader of its merge and protection sections.

### Residual risks

- **Candidate-code execution on `pull_request`:** `.github/workflows/pr-title.yml`
  runs on `pull_request`, so GitHub executes the workflow definition and
  `tools/pr_title_check.py` from the merge candidate. A pull request that
  edits the workflow or checker could weaken or bypass the check within the
  same PR; preventing that relies on the owner's exact-SHA review before
  merging (while branch protection still requires the `pr-title` check
  context to pass).
- **Editable squash merge fields:** `squash_merge_commit_title` and
  `squash_merge_commit_message` only set defaults in GitHub's merge dialog;
  GitHub still permits the merger to edit both fields before confirming.
  Keeping the PR title as the commit subject and the branch commit messages
  as the body therefore depends on the merger leaving the defaults intact
  (the post-merge `check` run on `main` still catches non-Conventional
  subjects, with ADR 0053's rename-and-force-push recovery as fallback).

## Verification note (2026-12-03)

The settings above were applied, and `pr-title` was added as a required
status check, on 2026-12-03. The read-only API reads listed under "Owner
verification" above (`gh api ...` GET requests only) returned these values
on 2026-12-03:

- Repository (`gh api repos/Dzobash/mustertrol`): `allow_squash_merge` true,
  `allow_merge_commit` false, `allow_rebase_merge` false,
  `squash_merge_commit_title` `PR_TITLE`, `squash_merge_commit_message`
  `COMMIT_MESSAGES`, `delete_branch_on_merge` true, `has_wiki` false,
  `has_projects` false.
- `main` branch protection (`gh api
  repos/Dzobash/mustertrol/branches/main/protection`): required status
  checks `strict` true with contexts `check` and `pr-title`, both from the
  GitHub Actions app; `required_pull_request_reviews` with
  `required_approving_review_count` 0; `enforce_admins` true (no bypass
  actors); `allow_force_pushes` false; `allow_deletions` false.
- No rulesets apply to `main`: `gh api
  repos/Dzobash/mustertrol/rules/branches/main` is empty and `gh api
  repos/Dzobash/mustertrol/rulesets` lists none, so the classic branch
  protection read above is the whole enforcement.
