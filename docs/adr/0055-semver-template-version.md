# 0055: Version the template with SemVer

Status: Accepted (owner, 2026-12-02)
Supersedes: 0045

Supersedes: [ADR 0045](0045-template-version-scheme.md) (version string format
and ordering; the development-only version lock, SHA-256 digest check and
historical version preservation continue under SemVer).

## Context

Consumers record `template_version` in `project.json`. Until now, that field
carried internal development codenames ending at `round-2t-v31`, which say
nothing about compatibility or whether a copy came from a tagged release or an
unpublished commit. Upcoming roadmap issues each bump `template_version`, so
the version scheme must change first.

Because the development version lock ([ADR 0045](0045-template-version-scheme.md))
requires a version bump on every change to fixed files or their selection,
unreleased work on `main` needs ordered pre-release versions that remain
distinct from published releases.

## Decision

1. **Use SemVer 2.0.0 for `template_version`, with `0.y.z` before `1.0.0`.**
   - Release versions have the form `MAJOR.MINOR.PATCH`, where each component
     is a non-negative integer without leading zeros (`0` or `[1-9][0-9]*`).
   - Pre-release versions on `main` have the form `MAJOR.MINOR.PATCH-dev.<n>`,
     where `<n>` is a positive integer starting at `1` without leading zeros.
   - No `v` prefix, no `+` build metadata and no other pre-release labels are
     permitted in `template_version`.
2. **Version unreleased work on `main` as pre-releases of the next planned release.**
   - Starting from `0.1.0-dev.1`, unreleased work toward `0.1.0` uses
     `0.1.0-dev.<n>`.
   - Any fixed-file, answer-key or selection change bumps `<n>`.
3. **Choose the next planned version after a release by impact.**
   - A fixed-file-only change after `0.y.z` starts the next patch series
     (`0.y.(z+1)-dev.1`).
   - An answer-key or selection change after `0.y.z` starts the next minor
     series (`0.(y+1).0-dev.1`). If an answer-key or selection change lands
     while a patch pre-release series is already in flight, the next version
     moves to the next minor series (`0.(y+1).0-dev.1`), which sorts strictly
     higher than `0.y.(z+1)-dev.<n>`.
4. **Cut releases in a release PR and mark them with Git tags.**
   - The release PR sets `template/manifest.json`, `template/version-lock.json`
     and `examples/integer-total/project.json` to the release version (for
     example `0.1.0`), which sorts strictly higher than its `-dev.<n>`
     pre-releases.
   - The Git tag `v<0.y.z>` (and `v<1.y.z>` from `1.0.0` onward) marks a
     release. `template_commit` ([ADR 0044](0044-reviewed-template-updates.md))
     still identifies unpublished commits and remains recorded for Git-based
     copies.
5. **Keep legacy codenames as history only and enforce strict SemVer ordering in the lock.**
   - `template/version-lock.json` keeps the historical `round-2*-v<n>`
     codenames unchanged as a historical prefix only.
   - All new `template_version` values and all new entries appended to
     `history` must be valid SemVer (`M.m.p` or `M.m.p-dev.N`).
   - `tools/version_lock.py` enforces numeric SemVer precedence (pre-release
     `<` release, numeric `<n>` comparison) on both `check` and `--update`:
     the dev counter and version must strictly increase, legacy codenames are
     refused after SemVer begins, malformed SemVer and leading zeros are
     refused, going backwards or reusing an earlier version is refused, and any
     change to locked fixed files or selection without a version bump is
     refused.
   - The lock's SHA-256 digest continues to cover manifest `files`, fixed
     sources, tailored starter sources (`files/.gitignore`, `files/mise.toml`)
     and `tailored_files`; extending the digest to the answer schema and
     answer-key metadata is tracked in the closed-answer-schema follow-up.

## Rejected options

- **Keep internal round codenames (`round-2t-v32`, ...).**
  - Cost: zero immediate code change.
  - Exit cost: high later, because every consumer repository records an opaque
    internal round label that carries no compatibility signal and cannot be
    ordered cleanly against releases.
- **Bump plain `0.y.z` release numbers on every `main` PR without pre-releases.**
  - Cost: small parser change.
  - Exit cost: moderate, because unreleased commits on `main` look identical
    to tagged releases and `0.1.0` cannot be reserved for the milestone release.
- **Allow arbitrary SemVer pre-release identifiers or `+build` metadata.**
  - Cost: slightly more permissive parser.
  - Exit cost: moderate, because SemVer 2.0.0 ignores `+build` for precedence
    (breaking strict ordering) and unstandardized pre-release labels invite
    inconsistent naming and sorting errors.

## Consequences

- `template/manifest.json`, `template/version-lock.json` and
  `examples/integer-total/project.json` move from `round-2t-v31` to
  `0.1.0-dev.1`, preserving all earlier `round-2*-v<n>` entries in
  `template/version-lock.json`'s `history`.
- Existing consumer repositories that recorded `round-2*-v<n>` in
  `project.json` remain valid inputs to `policy.validate()` and traceable
  through `UPDATING.md` and Git history.
- `tools/version_lock.py` and `tests/test_version_lock.py` enforce the new
  format and ordering on every local and CI `make check` run.
- Revisit trigger: before tagging `1.0.0`, review whether post-1.0 major-bump
  rules need additional automated checks beyond the lock's monotonic SemVer
  guard.
