# Round-2p skip-path and ignore validation

Part C builder: GPT-6.1-Sol (OpenAI), 2026-11-29. Branch:
`feat/round-2p-skip-paths`. Base: coordinator merge `bd86b4e`, combining part A
`59629ac` and part B `565bbbe`. Scanner pin remains Betterleaks v1.10.1.
[ADR 0042](../adr/0042-close-text-scan-skip-paths.md) amends ADR 0041's false
262-byte prefix claim, the fixed padding choice and name/ignore handling.

All rules and values used here are synthetic and temporary, including tokens
created at run time. Every run sets `PROJECT_PRIVACY_FILE` to a temporary
synthetic file; tests and scratch Git calls disable global/system configuration
and supply synthetic identities. The reused real binary was copied into scratch;
its existing source copy was not modified. No real personal-pattern file or
helper local-value source was accessed. No executable download, installation,
container operation, real remote push or forge write ran.

## Commits and attribution

Part A was built by GPT-6.1-Sol. Every item has a failing-test commit followed
by its fix, with the full suite run before each commit:

| Item | Test | Fix |
| --- | --- | --- |
| T1: ISO-safe messages and original lines | `d42b8e7` | `89c5433` |
| T3: strict message ignore translation | `96619e6` | `64042b8` |
| T5: guarded batch cleanup and retained summaries | `0532008` | `9a1a651` |
| T6: explicit UTF-8 and C-locale probes | `ff14954` | `97d1b75` |
| T7: independent safeguards and pre-reader fstat | `ee24d3d` | `59629ac` |

Part B was built by GLM 5.3 through Mistral Vibe:

| Item | Commits |
| --- | --- |
| T1: ISO-window worktree tests and fix | `443076a`, `bc2a87a` |
| T2: name-route tests and neutral scan-copy names | `9e98a01`, `64c2f1b` |
| T7: independent FIFO deadline | `cfd6d9e` |
| Keep synthetic skip fixtures clean under tier 3 | `565bbbe` |

All six part-B commits carry `Co-Authored-By: Mistral Vibe <vibe@mistral.ai>`
as the final trailer. Each message also names the model one paragraph above
that trailer, `Co-Authored-By: GLM 5.3 <noreply@z.ai>`. Git's trailer parser
shows only the final trailer, so it shows `Mistral Vibe <vibe@mistral.ai>` and
not the model line. The coordinator's merge `bd86b4e` repeats the claim that
the commits do not name the model. That merge message is not rewritten.
Part C checked those trailers and the merge message; it does not rewrite
attribution or history.
Part A and C commits name GPT-6.1-Sol in their trailers.

Part C's `7ca4431` extracts `scanner.padding_line()` and calls it from both
worktree copying and message writing. The normal 512-byte and ISO-safe 513-byte
lines and all callers' behavior are preserved. The two ignore translators remain
separate because message decoding and relative aliases differ from worktree
surrogate-escaped paths and absolute fingerprints. The documentation/version
commit adds ADR 0042, corrects current guides and the ADR index, appends dated
notes to historical ADR/evidence pages and sets `round-2p-v1` in the manifest
and example answers. No dependency, answer key or fixed-file entry is added.

## Executed again by part C

The full development `make check` passes after the shared-helper extraction:
**253 tests, OK**. Of the 24 opt-in real-binary test methods (nine message and
fifteen worktree), **20 run the binary**. The other four check copies or a
patched scanner and do not execute it:
`test_padding_line_finding_is_not_run_without_printing_text`,
`test_iso_window_padding_line_is_one_space_longer`,
`test_neutral_names_are_dotless_random_and_collision_free` and
`test_git_binary_inputs_keep_real_paths_and_bytes`. The final
documentation/version tree passes the same gate and test set. The reused real
scanner is on PATH; the gate uses blank synthetic rules, which warn and protect
no real identity. Opt-in fixtures use nonblank synthetic personal rules.
Formatting/local targets, instruction imports, privacy, Conventional Commit
history, catalogue, assembly and fixed-copy checks run in the gate. Fake-engine,
scanner-double and sample tests remain wiring evidence, not live engine results.

Those 24 opt-in methods are nine message and fifteen worktree tests, enabled
with `HISTORY_REAL_SCANNER`. Twenty of them execute the reused binary; the four
named above do not. The twenty execute real Git where needed.
The following results repeat the supplied A/B reports
and were also rerun by part C on the unified code:

| Fixture | Fresh part-C result |
| --- | --- |
| 40,000-byte commit message; `CD001` at body offset 32257 | Both tiers find original line 2, manual and `--pre-push` CLI |
| ISO message secret dismissal | Original-line secret entry dismisses tier 1; personal finding remains |
| Adjacent message signature offset | Both tiers still find the message |
| Worktree ISO signature at offset 32257, boundary lengths and neighboring offsets | Both tiers find original paths/lines; only the exact window gets 513-byte padding |
| Text `data.bin`, `icon.svg`, `notes.zip`, `notes.gz`, `notes.tar.md`, `photo.png` | Both tiers find the real path and original line 2 |
| `data.bin:github-pat:2` | Tier 1 dismissed; personal finding remains; wrong rule/line still finds the secret |
| `images.png/notes.md` and multiple files under a type-named directory | Both tiers retain real reported paths; combined secret scan reports both files |
| `pack.zip/notes.md` | Secret finding retains the real path; scan-copy listing retains that directory name |
| NUL-containing PNG fixture | Real name/bytes retained; upstream secret-tier name skip retained; neutral `.dat` control finds line 3 |
| Real ZIP with token only in its archive comment | Upstream handling retained: no secret finding from container comment bytes |
| Matching lock and vendored/generated fixtures | Upstream secret-tier name skips retained |
| Existing opening, line, ignore and embedded-mergetag regressions | All opt-in message cases pass |

Two additional fresh real-binary probes run outside the suite:

- **T4 global fingerprint:** an initially detected secret at `sample.txt:2` is
  dismissed in worktree and history patches by `sample.txt:github-pat:2`.
  A later commit with a different generated token at the same location is also
  dismissed in the history patch scan; a personal value there still fails tier 2.
- **Real archive boundary:** a plain `real.zip!inner.txt` member is found at its
  own line 2 in both tiers. A SQLite-looking member with the same kinds of values
  is skipped in both tiers, confirming that upstream members receive no adapter
  padding. This is a retained limit, not a passing coverage claim.

Probe assertions check that adapter output contains no source values. The first
T4 harness attempt omitted scanner metadata; it was corrected and rerun before
recording the results above. No implementation change was needed for that probe.

Part A's report also records nine scratch safeguard-removal mutations caught,
including a FIFO timeout instead of a suite hang. Those mutation runs are quoted
from part A, not repeated by part C. The associated regression tests, including
C-locale text I/O with `LC_ALL=C`, `PYTHONUTF8=0` and coercion disabled, run in the
combined gate. Part B's deadline probe runs in that gate too.

## Source checks and remaining coverage

Part C read the pinned default configuration, file/ignore sources, ISO matcher
and pinned archive identification, tar, MinLZ and Sz sources afresh. ADR 0042 lists
both name classes, exact source scopes and links. Class (a) includes the extra
`.mz` and `.s2` suffixes. Type-name rules apply to walked directories too;
archive-name identification uses only the base name. No scanner rules or pin
were changed. The supplied part-B report cites file-source lines 120–141 and
formats.go line 53; the fresh literal source reads place the archive route at
141–161 and base-name normalization at line 45. ADR 0042 uses the fresh locations.

Corrected 2026-11-29: a small real archive with no NUL in its first 8,000 bytes
is scanned as text and is not unpacked, so its members are not scanned unpadded
by upstream. The `real.zip!inner.txt` probe above remains the result for that
fixture. Git-binary files (NUL in the first 8,000 bytes) keep upstream names,
bytes and handling, including possible skips. Empty files are skipped upstream; empty messages are valid. Class (b)
name rules remain active. The accepted secret-filter defect, Git identity/header
exclusions, notes-ref scope, reflog/unreachable-object limits and Git 2.36 minimum
remain. Suppressions do not erase sensitive history or make a real secret safe.

## Changed fixed files to copy again

These are fixed target names in generated repositories. The inventory was
recomputed from each historical Git object against current template bytes and
Git's executable-bit mode, including additions. It does not compare incidental
checkout group permission bits. Example fixed copies retain the template's
actual bytes and modes, and all three tool copies stay byte-equal.
Copying this list does not authorize overwriting tailored files or accessing
external personal rules.

| Fixed target | Since 2k (`bd87c78`) | Since 2l (`dcfa551`) | Since 2m (`e1f9bee`) | Since 2n (`ca40bc3`) | Since 2o (`eac26b6`) |
| --- | --- | --- | --- | --- | --- |
| `AGENTS.md` | Changed | Unchanged | Unchanged | Unchanged | Unchanged |
| `docs/reference/checks.md` | Changed | Changed | Changed | Changed | Changed |
| `tools/history_messages.py` | Added | Added | Added | Changed | Changed |
| `tools/history_scan.py` | Changed | Changed | Changed | Changed | Unchanged |
| `tools/privacy.py` | Changed | Unchanged | Unchanged | Unchanged | Unchanged |
| `tools/privacy_init.py` | Changed | Changed | Changed | Unchanged | Unchanged |
| `tools/privacy_rules.py` | Changed | Changed | Changed | Unchanged | Unchanged |
| `tools/scanner.py` | Changed | Changed | Changed | Changed | Changed |

Counts: **8 / 6 / 6 / 4 / 3** changed fixed targets. The new ADR and validation
page, development guides/index and historical corrections are repository
documentation, not new fixed template entries. The copied AGENTS remains
137 lines. The manifest and tailored example answer version are `round-2p-v1`.
Design material, container runner and recipes are unchanged.

## NOT RUN

Real-owner scans/helper use; real `git push` or hook timing; Git below 2.36;
Git-generated signed mergetags (hand-built Git objects were exercised); arm64,
macOS and Windows; exhaustive per-suffix real-binary tests for every class (a)
name; a new scanner archive/signature verification or dependency vulnerability/
licence scan; hosted CI/enforcement, live containers, deployment and restore;
comprehensive Python lint, external link availability and Markdown anchors.
The source reads above do not establish general external-link availability.
Independent reviews of the final exact commit follow these builder checks.
No local result closes the container approval gate or authorizes publication.
