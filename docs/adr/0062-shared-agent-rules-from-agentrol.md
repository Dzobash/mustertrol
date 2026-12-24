# 0062: Copy shared agent rules from one master repository

Status: Accepted (owner, 2026-12-24)
Amends: 0022

## Context

[ADR 0022](0022-instruction-sources.md) makes `AGENTS.md` the only rule source
in this repository. The owner uses the same working rules in several projects.
Each project edited its own copy, so the copies drifted apart, and an
improvement in one project did not reach the others.

The owner now keeps a master copy in a private repository named `agentrol`.
This repository is public, so its readers and CI cannot open that master copy.

## Decision

Sections 1–8 of `AGENTS.md`, `.agents/routing.md`,
`.agents/publishing.md` and `.agents/dependencies.md` are exact copies of the
master files. Shared rules change in the master first and are then copied here
in a reviewed pull request.

The shared skills in `.agents/skills/` follow the same rule. `.claude/skills/`
holds exact copies of the skill folders, because the checks here refuse links.
`.agents/skills/shared.json` records the master commit they came from.

The shared quota check is copied too. It is a hook that runs before an agent
starts another one. A program on the owner's computer chooses the subscription
and the model for each job, and the hook refuses every other start. It
consists of `.agents/hooks.json`, `.agents/hooks/` and an entry in the settings
of each agent tool. Without that program, or with one that is too old, it
refuses every start, and all other work goes on.

Everything from `## 9.` on belongs to this repository, and so does
`.agents/project.md`. That includes the container approval gate, the
review-finding triage rule and the scanner scope guard, which moved with their
rules unchanged. `AGENTS.md` keeps what an agent must know before it could do
harm, and `.agents/project.md` holds the details, including the exact lists of
guarded paths. The split is needed because Gemini reads only the first 24,000
bytes of `AGENTS.md` and gives no warning. A test refuses a longer file.

The instruction check allows these files by exact name. The four rule files are
allowed only while `AGENTS.md` links each of them inline. Every other file in
`.agents/` outside the skill folders is still refused.

ADR 0022 still decides what agents follow here: the committed `AGENTS.md`, plus
the four rule files and the skill index it links. The master copy has no
authority over this repository until its text is merged. Agents need no access
to it.

This decision covers only work on this repository. The template ships none of
these rules or hooks to other projects. Its instruction check is the same
program, so it accepts the same file names there.

## Rejected options

| Option | Cost | Exit cost |
|---|---|---|
| Keep a separate version in each project | Every improvement is repeated by hand, and copies drift | None |
| Load the master at run time (submodule or link) | Breaks for public clones and CI, which cannot read a private repository | Medium: restore the files and remove the mechanism |
| Copy the master (chosen) | One reviewed pull request per project for each update | Low: remove the note in Section 9 and edit the files here |

For the size limit of `AGENTS.md`:

| Option | Cost | Exit cost |
|---|---|---|
| Leave `AGENTS.md` too long | Gemini silently misses the end, which holds the gates and the scope guard | None |
| Shorten the shared sections here | They differ from the master, and the next copy undoes it | Low |
| Move project details to `.agents/project.md` (chosen) | Agents open one more file before they plan, change or review | Low: move the text back |

## Consequences

- An edit made only here to a shared section or skill is lost at the next copy.
  The note in Section 9 warns about this. No automated check detects such an
  edit, because CI cannot read the master.
- Each update must compare the old and new text, so that no rule of this
  repository is lost. The pull request records the SHA-256 of the shared parts.
- An agent that ignores the link in Section 9 misses the details. The gates and
  the summary of the scope guard therefore stay in `AGENTS.md`.
- The shared sections use most of the 24,000 bytes. If they grow, Section 9 has
  almost no room left, so the master must stay short.
- [ADR 0061](0061-routing-file-trailer-addresses.md) exempts
  `.agents/routing.md` from the tier-3 scan. Review each copied diff for private
  data by eye.
- Revisit if the master becomes public, a second maintainer joins, or a shared
  rule does not fit this repository.
