# Contributing

Read [AGENTS.md](AGENTS.md) and the [ADRs](docs/adr/README.md). The code and
docs are [MIT licensed](LICENSE), per [ADR 0015](docs/adr/0015-licence.md).
Get the owner's explicit authorization before accepting outside contributions
or publishing or redistributing this work.

Use branches such as `feat/short-purpose` or `fix/short-purpose`. Keep one
coherent change per Conventional Commit (`feat:`, `fix:`, `docs:`, `test:`,
`chore:`); use a scope when useful. Link stable requirement IDs. Open small
draft pull requests after the owner authorizes publication. Use a
Conventional Commit subject in the PR title so GitHub's default merge
commit subject passes the history check. See [ADR 0053](docs/adr/0053-github-ci-and-native-security.md).

Run `make check` before a commit. Failed or unavailable gates block readiness
and must be reported; never weaken the gate to make it pass.
Consumer plain hooks and make setup live only in template/files/. This
development checkout has no make setup target; report installed-hook status.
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
