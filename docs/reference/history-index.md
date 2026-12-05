# History index

The round records below are historical evidence, kept in place and unchanged.
They describe what a checkpoint verified at its time, not the current
behaviour: read [checks](checks.md), [known issues](known-issues.md) and the
[ADR decisions in force](../adr/decisions-in-force.md) for the current state.
Open work lives in [issues](https://github.com/Dzobash/mustertrol/issues) and
the [roadmap](../roadmap.md). Since ADR 0055 the template version is SemVer
(`0.1.0-dev.12` now); the `round-2x-vN` names below are the old internal
versions.

## Round records

| Artefact | Version | Date | Historical status |
| --- | --- | --- | --- |
| [round-2b-maintenance.md](round-2b-maintenance.md) | none (candidate evaluation) | 2026-11-09 | Evidence only, not a recommendation or approval. The generator route is withdrawn by ADR 0028; no tool or image was approved from it |
| [round-2b-scan.json](round-2b-scan.json) | none (scratch image scan) | 2026-11-09 | Result `fail` for a scratch candidate only; not the repository toolchain |
| [round-2c-maintenance.md](round-2c-maintenance.md) | none (container boundary) | 2026-11-09 | Evidence only; adds one image pin. The runner is frozen by ADR 0054 |
| [round-2i-validation.md](round-2i-validation.md) | `round-2i-v1` | 2026-11-25 | Superseded: the helper input convention was replaced by ADR 0036 in round 2j; its development-gate NOT RUN result is historical |
| [round-2j-validation.md](round-2j-validation.md) | `round-2j-v1` | 2026-11-28 | Superseded: the history mirror could omit commits and was replaced by ADR 0037 |
| [round-2k-validation.md](round-2k-validation.md) | `round-2k-v1` | 2026-11-28 | Superseded in part: direct-history scanning stays; the C1 removal-check claim is corrected in round 2l |
| [round-2l-validation.md](round-2l-validation.md) | `round-2l-v1` | 2026-11-28 | Historical: explicit blank/keep/start-new helper choices (ADR 0038) and a dated correction to round 2k |
| [round-2m-validation.md](round-2m-validation.md) | `round-2m-v1` | 2026-11-28 | Superseded in part: merge-patch and pushed-object scope; message bodies were added in round 2n |
| [round-2n-validation.md](round-2n-validation.md) | `round-2n-v1` | 2026-11-28 | Superseded in part: scoped message bodies (ADR 0040); its limits were amended by ADR 0041 |
| [round-2o-validation.md](round-2o-validation.md) | `round-2o-v1` | 2026-11-29 | Superseded in part: its fixed-prefix padding claim was replaced by ADR 0042 in round 2p |
| [round-2p-validation.md](round-2p-validation.md) | `round-2p-v1` | 2026-11-29 | Historical: ISO-safe padding and class (a) name handling (ADR 0042); coverage claims are not proof of all encoded or archive content |
| [round-2q-validation.md](round-2q-validation.md) | `round-2q-v1` | 2026-11-29 | Historical: scan-copy canary; ADR 0043 was Proposed then, and is Accepted now |
| [round-2r-validation.md](round-2r-validation.md) | `round-2r-v1` | 2026-11-29 | Historical: kickoff wording (K1–K5) and the update guide; ADR 0044 is Accepted now |
| [round-2s-validation.md](round-2s-validation.md) | `round-2s-v1` to `round-2s-v4` | 2026-11-29 | Historical: v1 evidence is superseded by v2–v4; the fixed-file version scheme was replaced by SemVer (ADR 0045, ADR 0055) |
| [round-2t-validation.md](round-2t-validation.md) | `round-2t-v1` to `round-2t-v4` | 2026-11-29 | Superseded in part by ADR 0051 and ADR 0052 (later `round-2t` versions are recorded in those ADRs and in Git history, not in the file) |

## Facts that left known-issues

These round narratives are no longer in [known issues](known-issues.md); the
fixed items below need no issue.

- **Round 2s** (`round-2s-v1` to `-v4`) fixed template findings F1–F4, D1–D5,
  T2-2 and T2-3 (additional standards by ADR, tailored `.gitignore` and
  `mise.toml`, update-guide checks, nested ignore parsing, STD-32 wording).
  Not to be confused with the container findings F1/F2 of round 2d.
- **Round 2t** added the photo and document metadata checks (ADR 0049) and
  the push-history fixes of review 3 (ADR 0051): tier 3 over pushed blobs,
  trust only in the push target's refs, a metadata-first fix line, and
  `round-2t-v28` (the pre-push hook passes `--pre-push`; raw U+FEFF literals
  became escapes). Version note: `-v7` was used by both the push-history and
  the metadata branch; `-v8` is metadata alone, `-v9` their merge, `-v12`,
  `-v15`, `-v21` later merges, `-v22` adds `published_blobs` exemptions (ADR
  0052), `-v23`–`-v27` tighten their ADR header, regular-file and Git-version
  reading.
- **Kickoff trial 1** (2026-11-29): a coordinator played a new user while two
  models created repositories from `round-2q-v1` (`efcd530`); both passed
  `make check` and `make history-scan`, and fixed files matched bytes and
  modes. It used blank synthetic rules and did not test `make privacy-init`
  with a real user, scanner downloads, forges, pushes, strict/full-auto
  autonomy, the Claude adapters, third-party dependencies or macOS. Round 2r
  fixed its five wording findings K1–K5 in [KICKOFF](../../KICKOFF.md).
- **C-locale and encoding notes** (fixed by PR #42 under issue #6): the
  catalogue crash under `PYTHONUTF8=0`, the `structure()` skip of non-ASCII
  files and raw U+FEFF literals.

## Related ADRs

[ADR 0033](../adr/0033-betterleaks-round-2i-maintenance-stop.md) (superseded
by ADR 0034) records the round-2i maintenance stop.
