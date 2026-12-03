# mustertrol

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/mustertrol-logo-dark.svg">
    <img src="docs/assets/brand/mustertrol-logo.svg" alt="mustertrol" height="72">
  </picture>
</p>

Start a repository with an AI interview and a small set of tested files.
Tell your AI to follow [KICKOFF.md](KICKOFF.md), then answer four questions:
what you are making, where it lives, who can see it, and which AI tools you use.
You get one check command, secret and personal-data checks, decision records,
independent review and dependency-maintenance rules, and reports of missing checks.
Programs also start with structured logs that can be read as JSON.
Seven standards ship; the rest stay in the template until you choose to add them.
The AI copies tested files exactly and writes the parts specific to your project.
Creating files needs Git and file access; running checks also needs Python and make.
The scanner is obtained separately by your chosen route, with no silent download.
For a repository made from an older template, follow the
[update guide](UPDATING.md). It uses Git and file access to propose reviewed
changes on a new task branch.

For example:

> **You:** Use mustertrol for a small command that totals integers.
>
> **AI:** Where should it live: a hosted Git service or only a local folder?
>
> **You:** Local and private, with no AI tools in the new repository.
>
> **AI:** I recommend Python's standard library for this size of command.
> **Your answers:** open question first: use `make scanner` or a user-managed
> install? I recommend `make scanner` on supported Linux systems; you choose.
> Local and private, no AI tools (you); normal autonomy and user-approved
> branch merges (my recommendations). Here are all remaining answers and
> the file list, marked the same way.
>
> **Comes with the template:** seven standards, including flat logs and short
> decision records; make, Git hooks, the pin file and Betterleaks. Each gets
> one plain-language line explaining its role here. You can change one later
> with a decision record.
>
> **What the AI would pick itself:** Python 3.14 and standard-library logging,
> unittest, JSON and argparse; Markdown docs; a root command with tests/ and
> docs/. A compiled CLI adds a build step; extra libraries and a publishing
> tool add upkeep. These picks cost no service fees and are easy to replace
> for a small command. Here is each choice with alternatives and costs.
>
> Reply OK, or name the lines to change. I will create nothing until you answer.

See the [working integer-total example](examples/integer-total/README.md),
including its program, log contract, tests and tailored decisions.
It demonstrates the files, not a completed real-user kickoff.

Tested on Linux only (Git 2.56.1; testing on the Git 2.36 minimum is NOT RUN).
Running this template repository's full development gate (`make check`) needs
Git 2.45 or later (for `published_blobs` exemption tests), full Git history
(no shallow clone), and the pinned Betterleaks binary, either installed via
`make scanner` at `.tools/betterleaks/betterleaks` (used by default when
`HISTORY_REAL_SCANNER` is unset) or on `PATH` together with
`HISTORY_REAL_SCANNER` set to its absolute path. `HISTORY_REAL_SCANNER` only supplies the
unit-test probes (as an absolute path to a non-symlink regular executable
file), while the other gate stages still need a discoverable scanner
(`.tools/betterleaks/betterleaks` or on `PATH`). Any skipped unit test prints
`NOT RUN`, never prints the final gate `PASS` (earlier stages still print
their own passes), and exits non-zero both locally and in CI. macOS is
untested. Windows is unsupported in version 1.
The [MIT-licensed](LICENSE) source has been public on GitHub since 2026-12-01.
As of 2026-12-02, there are no tagged releases. New pushes and release
publication require the owner's authorization.

GitHub Actions runs `make check` on the pinned Python in `mise.toml` (with
`HISTORY_REAL_SCANNER` set so real-scanner tests execute and any skipped test
fails the gate) and runs the sample suite on Python 3.11. The earlier
[passing run on 2026-12-01](https://github.com/Dzobash/mustertrol/actions/runs/46752368724)
used an empty personal-pattern file and predated `HISTORY_REAL_SCANNER` in CI.
See [ADR 0053](docs/adr/0053-github-ci-and-native-security.md)
for the hosted controls and the local checks they leave to the owner.
Kickoff trial 1 used blank synthetic personal rules. The
[round-2s validation](docs/reference/round-2s-validation.md#remaining-limits-and-not-run)
records a real-user privacy trial, a real consumer update trial and full
dependency vulnerability and licence scans as NOT RUN. Betterleaks has a
[known detection limit](docs/reference/known-issues.md). The example's exact
runtime check needs the recorded Python version.

[Documentation](docs/README.md) · [Contributing](CONTRIBUTING.md) ·
[Security](SECURITY.md) · [Decisions](docs/adr/README.md) ·
[Licence](LICENSE) (MIT)

mustertrol generalises practices developed in [apptrol](https://github.com/Dzobash/apptrol).
Development rules and the container runner belong to this template's
development checkout and are not copied into new repositories.
