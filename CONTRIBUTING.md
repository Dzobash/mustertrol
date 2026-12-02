# Contributing

Read [AGENTS.md](AGENTS.md) and the [ADRs](docs/adr/README.md). The code and
docs are [MIT licensed](LICENSE), per [ADR 0015](docs/adr/0015-licence.md).
Get the owner's explicit authorization before accepting outside contributions
or publishing or redistributing this work.

Use branches such as `feat/short-purpose` or `fix/short-purpose`. Keep one
coherent change per Conventional Commit (`feat:`, `fix:`, `docs:`, `test:`,
`chore:`); use a scope when useful. Link stable requirement IDs. Open small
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
new head a short focused review before pushing. Recover a bad subject on
`main` by the
[ADR 0053](docs/adr/0053-github-ci-and-native-security.md) precedent: with
the owner's approval, rename it with the same tree and parents in a single
force-push, restore the block, and record a dated note.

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
Never bypass an installed hook. If a fresh clone has none, report that gap.
The current gate uses the pinned upstream Betterleaks release, with its
accepted detection limit documented in the checks and known-issues pages.

Use only the [audited rootless runner](docs/how-to/containers.md) for container
work. While bootstrap is open, every pull, build and run needs owner approval.
Every AI commit names its model in a Co-Authored-By trailer.

Before **every** push, get an independent local review on the exact commit.
Use a new session for one tool or a different allowed provider with several.
Record executed and unrun checks. Fixes invalidate the previous review SHA.
Changes to the public GitHub repository, including pushes and releases,
require the owner's authorization.

Documentation follows [Diátaxis](docs/explanation/architecture.md). New rules
have one home; decisions change through superseding ADRs. Improvements learned
in consumers become template proposals and later reviewed branch changes.
No automated update route is shipped.
