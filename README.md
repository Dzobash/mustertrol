# mustertrol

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

For example:

> **You:** Use mustertrol for a small command that totals integers.
>
> **AI:** Where should it live: a hosted Git service or only a local folder?
>
> **You:** Local and private, with no AI tools in the new repository.
>
> **AI:** I recommend Python's standard library for this size of command.
> Here are the alternatives, their costs, and the complete proposed answers
> and file list. I will wait for your decision before creating it.

See the [working integer-total example](examples/integer-total/README.md),
including its program, log contract, tests and tailored decisions.
It demonstrates the files, not a completed real-user kickoff.

Tested on Linux only. macOS is untested; Windows is unsupported in version 1.
There is no release, and the licence has not been chosen: do not publish or
redistribute this checkout. The real scanner, full dependency scans, hosted CI
and timed real-project trials remain unverified. Betterleaks has an accepted
[detection limit](docs/reference/known-issues.md); a passing scan is no guarantee.
The example's exact runtime check also needs the recorded Python version.

[Documentation](docs/README.md) · [Contributing](CONTRIBUTING.md) ·
[Security](SECURITY.md) · [Decisions](docs/adr/README.md)

mustertrol generalises practices developed in apptrol; its owner will supply
the source link. Development rules and the container runner belong to this
template's development checkout and are not copied into new repositories.
