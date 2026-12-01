# 0052: Exempt exact blobs already published

Status: Accepted (owner, 2026-12-01)

## Context

Since the 2026-12-01 note in [ADR 0051](0051-push-target-scope-and-history-tier-three.md),
a new branch has every pushed commit checked. A metadata or tier-3 finding in a
file version the public repository already holds then blocks every new branch.
Today's remedies are an owner-approved history rewrite or an exact-path
exemption (`metadata_files` or `tier3_files`), which covers every future version
of that path too. The council (Opus) suggested a narrower option for the owner.

## Decision

The owner accepted the proposal on 2026-12-01. `project.json` may list
`published_blobs`, each an exact `{"path", "blob"}` pair with the full Git blob
ID, and `published_blobs_adr`, an ADR in `docs/adr/` that mentions every listed
blob ID. The list in `project.json` is the authority; the ADR records the
decision. Both are read as regular files (not symlinks) from the pushed
commits, never from the working tree and without lazy fetching (Git 2.45 or
later; older Git applies no exemption),
and a pair is exempt only when every pushed tip lists it. The ADR counts as
accepted only when its fixed header (a `# ` title line, a blank line, then the
status line) says `Status: Accepted`; later text, notes, comments and code
blocks never count. The pre-push metadata and tier-3 checks skip exactly those
(path, blob) pairs and print a WARN for each on every push. Any other version
of the path, or the same blob under another path, is still checked. Both keys
are optional; missing means none. Worktree, index and secret or personal
history scans are unchanged.

### Exempt versions in this repository

Both versions have been public on `main` since 2026-11-29. The tier-3 hit is
a vendored-directory fixture path naming a public code-hosting site, not
infrastructure; `565bbbe` already replaced it with another public host.

| Path | Blob | Added in |
| --- | --- | --- |
| `tests/test_worktree_skips.py` | `ca1ac761c81036796e8d3b828d7219898800c798` | `9e98a01` |
| `tests/test_worktree_skips.py` | `6bb1ac51004baefbca741e78f161a048a1c15413` | `64c2f1b` |

## Rejected options

- Path exemptions only (today): no work, but they also exempt future versions.
- Trusting the remote (the earlier option A): rejected by the council because an
  advertised tip does not prove the target holds its history.
- A blob list kept outside Git: harder to review; not proposed.

## Consequences

About 15 lines of local logic, no network and no dependency. Each listed blob is
a reviewed, permanent exception for content that is already public; listing it
publishes nothing new. Exit cost: remove the field and the check.
