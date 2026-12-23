# 0062: Copy shared agent rules from one master repository

Status: Proposed
Amends: 0022

## Context

[ADR 0022](0022-instruction-sources.md) makes `AGENTS.md` the only rule source
in this repository. The owner uses the same working rules in several projects.
Each project edited its own copy, so the copies drifted apart, and an
improvement in one project did not reach the others.

The owner now keeps a master copy in a private repository named `agentrol`.
This repository is public, so its readers and CI cannot open that master copy.

## Decision

Proposed: Sections 1–8 of `AGENTS.md` and all of `.agents/routing.md` are exact
copies of the master files. Shared rules change in the master first and are
then copied here in a reviewed pull request.

The shared skills in `.agents/skills/` follow the same rule. `.claude/skills/`
holds exact copies of the skill folders, because the checks here refuse links.
`.agents/skills/shared.json` records the master commit they came from.

Everything from `## 9.` on belongs to this repository. That includes the
container approval gate, the review-finding triage rule and the scanner scope
guard, which moved there with their rules unchanged.

ADR 0022 still decides what agents follow here: the committed `AGENTS.md`, plus
the `.agents/routing.md` and skill index it links. The master copy has no
authority over this repository until its text is merged. Agents need no access
to it.

This decision covers only work on this repository. What the template ships to
other projects does not change.

## Rejected options

| Option | Cost | Exit cost |
|---|---|---|
| Keep a separate version in each project | Every improvement is repeated by hand, and copies drift | None |
| Load the master at run time (submodule or link) | Breaks for public clones and CI, which cannot read a private repository | Medium: restore the files and remove the mechanism |
| Copy the master (proposed) | One reviewed pull request per project for each update | Low: remove the note in Section 9 and edit the files here |

## Consequences

- An edit made only here to a shared section or skill is lost at the next copy.
  The note in Section 9 warns about this. No automated check detects such an
  edit, because CI cannot read the master.
- Each update must compare the old and new text, so that no rule of this
  repository is lost. The pull request records the SHA-256 of both shared parts.
- [ADR 0061](0061-routing-file-trailer-addresses.md) exempts
  `.agents/routing.md` from the tier-3 scan. Review each copied diff for private
  data by eye.
- Revisit if the master becomes public, a second maintainer joins, or a shared
  rule does not fit this repository.
