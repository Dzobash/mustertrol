# Round-2q scan-copy canary validation

Builder: Grok 4.7 (xAI), 2026-11-29. Branch: `feat/round-2q-last-scanner-round`.
Base: `b4eeebc`. [ADR 0043](../adr/0043-scan-copy-canary-and-scanner-stop.md)
records the tier-1 canary and the stop on further scanner work.
[ADR 0042](../adr/0042-close-text-scan-skip-paths.md) keeps its decision; its
ISO citation and small-archive sentence are corrected in a dated note.

Status note (2026-11-29, round 2s): the owner has now accepted
[ADR 0043](../adr/0043-scan-copy-canary-and-scanner-stop.md). The Proposed
status recorded below describes round 2q, not the current decision.

All rules and values used here are synthetic and temporary, including tokens
created at run time. Every run sets `PROJECT_PRIVACY_FILE` to a temporary
synthetic file and disables global and system Git configuration. The reused
real binary was copied into scratch; that copy was not modified. No real
personal-pattern file or helper local-value source was accessed. No executable
was downloaded. No container operation, push or forge write ran.

## Commits

Each code item has a failing-test commit and a fix, except U7. U7 only adds
tests: case-folding and the `.mz` and `.s2` suffixes were already implemented,
so a red commit would not show a missing behavior.

| Item | Test | Fix |
| --- | --- | --- |
| U3: silent tier-1 pass when the scan copy is unread | `0e0cf84` | `26d6989` |
| U5: message ignores split on newline only | `02e7bc7` | `befa46f` |
| U6: personal rules read and written as UTF-8 | `9583e3d` | `d03d627` |
| U7: case-folded names and `.mz` / `.s2` | `c02155a` | already present |

`77fbeab` adds ADR 0043, the known limits, the ADR 0042 corrections, the
round-2p page corrections and `round-2q-v1`. `1b5b753` marked ADR 0043 Proposed:
the council decided round 2q while the owner was on full auto, and it awaited
the owner's confirmation. `c0a414f` adds the failing canary-match tests.
`eb953a9` makes the canary path match exact, leaves a report `findings()`
must reject unchanged, and corrects the history-name and `TMPDIR` wording
below. This commit adds the outside-path and bad-report subtests, drops the
stray comma on the checks page, and states which commit each count below
belongs to.

## Suite

`python3 -m unittest discover -s tests` from this worktree, with a temporary
`PROJECT_PRIVACY_FILE` and Git config pointed at `/dev/null`. Each line is
that commit, without `HISTORY_REAL_SCANNER` and with the reused Betterleaks
v1.10.1 binary on `PATH` and in `HISTORY_REAL_SCANNER`:

- `77fbeab` and `1b5b753`: **260 tests, OK** (skipped 27 without the binary,
  2 with it).
- `c0a414f`: **262 tests, FAILED (failures=3)** (skipped 28 without the binary,
  3 with it). Only the new canary-match subtests failed.
- `eb953a9`: **262 tests, OK** (skipped 28 without the binary, 3 with it).
- This commit: **262 tests, OK** (skipped 28 without the binary, 3 with it).
  The new checks are subtests of the existing double-only method, so the run
  count stays 262.

The three skips with the binary are the scanner-double-only canary tests on
the real class. Twenty-five opt-in tests run only when the binary is set.

## Real binary, items 1–3

U3. `test_filtered_tmpdir_is_not_run_and_plain_tmpdir_finds_the_token` passed
against the reused binary. With `TMPDIR` under `node_modules/`, the process
exits nonzero and its stdout is exactly
`tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)`. The token
is not printed. With an ordinary `TMPDIR`, tier 1 still reports `notes.txt`
line 2 and does not print that NOT RUN line, the token, or the canary name.

U5. The newline-only ignore tests passed in the same real-binary run. They
check the translator: a dismissal hidden after a carriage return, vertical
tab, form feed, file separator, U+0085 or U+2028 stays inside the comment, and
a CRLF entry still shifts the line by one. Those tests do not execute the binary.

U6. `test_personal_text_is_utf8_under_the_c_locale` passed for `tools/` and
`template/files/tools/` in that run. The child uses `LC_ALL=C`, `PYTHONUTF8=0`
and a double. It checks that the rules round-trip and that the tier-2 config
bytes are the same UTF-8. It does not execute the binary.

## Changed fixed files

Recomputed with `git diff --stat <base> -- template/files/` against this tree.
`history_messages.py` is absent at the 2k, 2l and 2m bases, so those cells say
Added. Executable bits did not change. Ignored bytecode is not a fixed file.

| Fixed target | Since 2k (`bd87c78`) | Since 2l (`dcfa551`) | Since 2m (`e1f9bee`) | Since 2n (`ca40bc3`) | Since 2o (`eac26b6`) | Since 2p (`b4eeebc`) |
| --- | --- | --- | --- | --- | --- | --- |
| `AGENTS.md` | Changed | Unchanged | Unchanged | Unchanged | Unchanged | Unchanged |
| `docs/reference/checks.md` | Changed | Changed | Changed | Changed | Changed | Changed |
| `tools/history_messages.py` | Added | Added | Added | Changed | Changed | Changed |
| `tools/history_scan.py` | Changed | Changed | Changed | Changed | Unchanged | Unchanged |
| `tools/privacy.py` | Changed | Changed | Changed | Changed | Changed | Changed |
| `tools/privacy_init.py` | Changed | Changed | Changed | Unchanged | Unchanged | Unchanged |
| `tools/privacy_rules.py` | Changed | Changed | Changed | Unchanged | Unchanged | Unchanged |
| `tools/scanner.py` | Changed | Changed | Changed | Changed | Changed | Changed |

Counts: **8 / 7 / 7 / 5 / 4 / 4**. The new ADR and this page are repository
documentation, not new fixed template entries. The copied AGENTS remains
137 lines. The manifest and the example answer version are `round-2q-v1`.
The three `scanner.py` copies and the three `history_messages.py` copies are
byte-equal. The template and example privacy modules match each other; the
development privacy module keeps its own path names and the same UTF-8 reader.
Design material, the container runner and recipes are unchanged.

## NOT RUN

`make check` as a target beyond this unittest suite; real-owner scans or
helper use; a real `git push` or hook timing; Git below 2.36; arm64, macOS
and Windows; a new scanner download, signature check or dependency review;
hosted CI, containers, deployment and publication. The merge message
`bd86b4e` was not rewritten. History patches of image, font, document and
`.bin`/`.gem` names stay a known limit, not a code change; archive-named
history patches are scanned. No local result closes the container approval
gate or authorizes publication.
