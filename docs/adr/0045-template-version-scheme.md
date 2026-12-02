# 0045: Bump the template version when fixed files change

Status: Accepted (owner, 2026-11-29)
Superseded-by: 0055

## Context

The same `template_version` has covered commits whose fixed files differed.
There is no release yet, so no Git tag identifies a published template.

## Decision

Bump `template_version` on every change to fixed files or their selection.
This round uses `round-2s-v1`. In the development repository only, never in
the copied selection, `template/version-lock.json` stores that version and one
SHA-256 digest. The digest covers every manifest `files` entry (source,
target, conditions), each source's bytes and executable bit, and the
`tailored_files` list. The check fails when the digest changes while the
version does not, and says to set a new `template_version` and run
`python3 tools/version_lock.py --update`. `--update` refuses that mismatch.
The lock version must equal the manifest version. Git tags mark releases
once the template is published.

## Rejected options

Reusing a version across fixed-file edits leaves the version string ambiguous.
Tagging unpublished commits would present them as releases. Skipping the lock
would hide a version that no longer matches the files.

## Consequences

Updaters see a new `template_version` for each fixed-file change. Tags are
not a substitute for `template_commit`. Copies that lack `template_commit`
still use [ADR 0044](0044-reviewed-template-updates.md)'s candidate-commit
rule. The lock is not copied into new repositories.

## Clarification (2026-11-29, round 2s fixes)

Version `round-2s-v2` also locks the bytes and executable bits of the tailored
starter sources, `template/files/.gitignore` and `template/files/mise.toml`.
The lock's `history` list includes earlier version names from manifest Git
history. `--update` refuses a previously used name; an unchanged current lock
may be checked or written again. Symlink checks stop at `template/`, allowing
a checkout beneath symlinked host folders while refusing symlinks inside the
template tree. The lock and its history remain development-only.

## Status note — 2026-12-02

Superseded by [ADR 0055](0055-semver-template-version.md) for the
`template_version` format and ordering rules. New versions use SemVer
(`0.y.z` and `0.y.z-dev.<n>` before `1.0.0`, starting at `0.1.0-dev.1`),
while the development-only version lock, SHA-256 digest check and historical
`round-2*-v<n>` entries in `template/version-lock.json` remain.
