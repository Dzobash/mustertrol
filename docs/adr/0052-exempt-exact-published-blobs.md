# 0052: Exempt exact blobs already published

Status: Proposed

## Context

Since the 2026-12-01 note in [ADR 0051](0051-push-target-scope-and-history-tier-three.md),
a new branch has every pushed commit checked. A metadata or tier-3 finding in a
file version the public repository already holds then blocks every new branch.
Today's remedies are an owner-approved history rewrite or an exact-path
exemption (`metadata_files` or `tier3_files`), which covers every future version
of that path too. The council (Opus) suggested a narrower option for the owner.

## Decision

Open; the owner decides. Proposal: an owner-accepted list of exact Git blob IDs
(for example `published_blobs` in `project.json`, named in an accepted ADR) that
pre-push skips. Any change to the file gives a new blob ID and is checked again.

## Rejected options

- Path exemptions only (today): no work, but they also exempt future versions.
- Trusting the remote (the earlier option A): rejected by the council because an
  advertised tip does not prove the target holds its history.
- A blob list kept outside Git: harder to review; not proposed.

## Consequences

About 15 lines of local logic, no network and no dependency. Each listed blob is
a reviewed, permanent exception for content that is already public; listing it
publishes nothing new. Exit cost: remove the field and the check.
