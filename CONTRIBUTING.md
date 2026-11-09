# Contributing

Read [AGENTS.md](AGENTS.md) and the [ADRs](docs/adr/README.md). The licence is
undecided: get the owner's decision before accepting outside contributions
or redistributing this work.

Use branches such as `feat/short-purpose` or `fix/short-purpose`. Keep one
coherent change per Conventional Commit (`feat:`, `fix:`, `docs:`, `test:`,
`chore:`); use a scope when useful. Link stable requirement IDs. Use draft,
small PRs and squash on merge once a forge exists.

Run `make check` before a commit. A pre-commit framework configuration calls
the same command, without changing files. Install the framework only through
a reviewed tool container or another explicitly approved mechanism; host
Python package installs are not the default. Hook installation is not yet
automated. Commit-message checking also runs in `make check` against history.

Before **every** push, get an independent local review on the exact commit.
Use a new session for one tool or a different allowed provider with several.
Record executed and unrun checks. Fixes invalidate the previous review SHA.
Publication requires owner authorization. No remote exists for this build.

Documentation follows [Diátaxis](docs/explanation/architecture.md). New rules
have one home; decisions change through superseding ADRs. Improvements learned
in consumers become template proposals and travel through `copier update`.
