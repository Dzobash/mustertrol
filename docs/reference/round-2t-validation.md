# Round 2t validation: photo and document metadata

Date: 2026-11-29. Version: `round-2t-v4` (built as `round-2t-v1`, fixed as `-v2` and `-v3`; `-v4` corrects one sentence of the copied checks page). Builder: GPT-6.1-Sol.
Base: coordinator merge `8fea5f0` of parts A, B1, B2 and D.

## Scope and regression evidence

Part C wires both metadata modules into the full current-file inventory and
adds cleanup, exact-path accepted-ADR exemptions, docs and the version lock.
The cleanup tool is standard-library only; it validates before writes, refuses
external paths/symlinks/non-regular files, backs up originals, replaces
atomically, re-checks and reports only removed kinds. In round-2t-v1, both
hooks ran the worktree metadata check through `make check`; staged and pushed
blobs were not checked. The fix below closes that gap. No hook is bypassed.

The base suite reproduced **354 tests, 2 failures, 2 errors, 28 skipped**.
One error was the expected stale version lock. The other three were test
assumptions: ODF used a fake, malformed PNG, so the real image module correctly
reported unreadable and refused cleanup; the absent-module test did not
simulate an import failure once the image module was present. The fixtures
now use a valid synthetic PNG, and the absence test blocks the import.
Stub tests restore the module cache and no longer depend on test order.
No document/image production interaction bug caused those three failures.

Wiring the full inventory exposed two separate production detection bugs:
SVG searched for any quoted tag in source, and PDF searched for any quoted
header literal. New regressions failed before the fixes. SVG now recognizes
an XML root (after the prolog). Round-2t-v1's PDF heuristic recognized a starting header or a complete header line
within 1024 bytes, and Markdown quoting a `%PDF-` line was misclassified. The current
`_is_pdf` accepts a starting `%PDF-`, or a `%PDF-n.n` marker within the first 1024
bytes plus indirect-object syntax (`n n obj`) anywhere. This keeps support for PDFs
with a few leading bytes. Plain text quoting a version marker is not a PDF.
Content recognition also takes precedence over another module's extension
hint, so an OOXML document named `.png` is checked as a document. Its
regression failed before the shared dispatch fix. No inventory is excluded.

Real-module regressions cover embedded PNG detection and cleanup in OOXML and
ODF, raw unchanged zip entries, compression and ODF mimetype order, idempotence,
PDF JPEG detection, and malformed embedded-image refusal. Gate/cleanup tests
cover tracked plus untracked Git-binary inputs, ignored files, warnings and
remedies without values, exact accepted exemptions, malformed answer fields,
backup bytes and permissions, symlinks/FIFO/external paths, atomic-write failure,
literal Make arguments, copy equality and gate wiring.

## Executed checks

- Without real-scanner opt-in: **374 tests, OK (28 skipped)**.
- With the supplied real scanner first on PATH and in `HISTORY_REAL_SCANNER`:
  **374 tests, OK (3 skipped)**.
- Real-binary `make check`: **PASS**, including **374 tests (3 skipped)**,
  both privacy scans, metadata, formatting/local links, instruction imports,
  Conventional Commit history, catalogue, sample assembly and the example.
- `git diff --check` and version lock: **PASS**. All **35 unconditional fixed
  example files** match template bytes/modes; all three metadata tool copies
  match. Source recognition regressions were also run failing before their fixes.
All runs use one authorized temporary directory, `TMPDIR` set there, a mode
0600 synthetic `rules = []` file, and `GIT_CONFIG_GLOBAL` and
`GIT_CONFIG_SYSTEM` set to `/dev/null`. The supplied real Betterleaks binary
is reused in place, never modified. Git configuration isolation stays enabled.
No real personal file, photo or document is opened. Fake-engine tests are
simulations; no container is pulled, built or run.

The template and example fixed files retain byte/mode equality. Copied
`checks.md` is 117 lines and `AGENTS.md` is 130, below their limits. New fixed
file: `tools/strip_metadata.py`; metadata modules and personal-rules help were
added by the merged parts. No executable modes change in part C.

The 11 changed `template/files/` paths for round-2t-v1 (relative to that
prefix, compared with the pre-round-2t base `bcb0191`) are:

- `AGENTS.md`
- `Makefile`
- `docs/reference/checks.md`
- `docs/reference/personal-rules.md`
- `docs/reference/scanner-details.md`
- `tools/check.py`
- `tools/metadata_documents.py`
- `tools/metadata_images.py`
- `tools/policy.py`
- `tools/privacy_init.py`
- `tools/strip_metadata.py`

## Round-2t-fix: builder S, gate and cleanup

Base: `8db07dd`. Section S items 1–5 are implemented. `make check` and
pre-commit read both worktree files and index blobs, including Git's temporary
commit index. Pre-push reuses the history scan's pushed-update scopes and
checks each added/changed blob, including intermediate commits and merge
resolutions; deletions are skipped. A persistent Git object reader and
per-path/content deduplication avoid repeated parsing. The gate no longer
trial-strips files to select a remedy. Cleanup reminds the user to stage the
cleaned file, and PDF cleanup prints the fixed export remedy.

The pure exemption field validator lives in `policy.py`, shared by policy and
metadata checks. A byte-equal development copy avoids importing file parsers
when loading policy alone. Copied checks help is
116 lines, lists unsupported/unchecked formats, and describes GIF/SVG manual
cleanup and JPEG post-end-marker removal. All review lows are collected in
[known issues](known-issues.md#round-2t-metadata-coverage-limits). Personal-rules
help distinguishes the final folder's mode from intermediate parents and
places leftover removal at the start of the run.

Builder S executed checks (synthetic data only):

- Offline suite: **385 tests, 0 failures, 1 expected lock error, 28 skipped**.
- Reused real-scanner suite: **385 tests, 0 failures, 1 expected lock error,
  3 skipped**.
- Real-scanner `make check`: **FAIL only at the unchanged version lock**;
  privacy, worktree/index metadata, formatting/local links, instructions,
  catalogue and sample checks passed; its suite ran **385 tests, 3 skipped**.
- Targeted metadata/gate suite: **25 tests, PASS**. Standalone policy suite:
  **7 tests, PASS**. Bypassing either index or pushed-blob enumeration makes
  its dirty-blob regression fail as expected.
- `git diff --check`: **PASS**. All **35 unconditional fixed example files**
  match template bytes/modes; the three strip/policy copies match.
- Lines: `strip_metadata.py` **188 -> 281** (new blob gate included), fixed
  `policy.py` **56 -> 64** plus a byte-equal development copy, development
  `check.py` **288 -> 288**, copied `checks.md` **117 -> 116**.

Combined round-2t fix (coordinator merge of S `68a37c6`, G `ee33319`, N `c07a1d7`):
template version **`round-2t-v2`**, lock refreshed. `python3 -m unittest discover -s tests`:
404 tests OK, 28 skipped; with the real scanner: 404 OK, 3 skipped. Real-binary `make check`:
PASS. Module sizes: `metadata_images.py` 1,184 -> 621 lines, `metadata_documents.py`
1,332 -> 981, `strip_metadata.py` 188 -> 281. Independent Opus/Neon delta review follows
this exact commit.

## Round-2t fix 2: gate and docs (builder S)

Superseded in part by [ADR 0051](../adr/0051-push-target-scope-and-history-tier-three.md)
(round-2t-v5 and -v6): only the push target's refs count, and the fix line quoted below
was replaced. This record keeps the original wording.

Pre-push checks only blobs of commits not yet on any remote (`git rev-list <tips>
--not --remotes`); with no known remote it checks every pushed commit. An old dirty blob
already on a remote no longer blocks new branches. The hook sets
`MUSTERTROL_PRE_PUSH=1` for its `make check`, which then skips the index blobs only
(worktree files, secret and privacy checks are unchanged), so unrelated staged files do
not fail a push. A dirty pushed blob prints "this file is dirty in an unpushed commit:
clean it, `git add`, and amend or add a commit before pushing"; the strip line is
shown only when the worktree copy is still dirty. Fix lines follow a small table
(GIF: remove the comment in your editor; SVG: export as plain SVG; Markdown/text never
get a strip line). `history_scan.py` is unchanged.

Combined tree (coordinator merge of S `88d75f2`, G `3205f4f`, N `5a9d78b`, plus the coordinator's pre-commit hardening: the hook clears `MUSTERTROL_PRE_PUSH` so a leftover setting cannot skip the staged check, with a test that fails without it): template version **`round-2t-v3`**, lock refreshed. 421 tests OK, 28 skipped; with the real scanner 421 OK, 3 skipped; real-binary `make check` PASS. Sizes: `metadata_images.py` 638, `metadata_documents.py` 1,021, `strip_metadata.py` 333 lines.

## Limits and NOT RUN

Independent review of the final exact commit follows the builder checks.
NOT RUN: real-owner privacy/helper use, a new kickoff/usability trial,
real history cleanup, scanner download or new dependency maintenance review,
network/forge/CI/push checks, external links and comprehensive anchor/style
validation, real containers, macOS/Windows, deployments, restores and production.

Visible PDF/Office text is not compared with personal rules. PDF strip awaits
a maintenance-checked library and owner decision; video/audio and historical
metadata outside the push scopes are outside this check. The T2-5 conservative ignore-negation class,
T2-4 volume concern and existing scanner limits remain. See
[known issues](known-issues.md#round-2t-metadata-coverage-limits).
No new dependency or policy choice beyond the brief is introduced. Backups
use private unique folders containing `original`; unchanged cleanup writes
nothing. Local static results establish no live runner or production result.

## Final checks and follow-up (2026-11-29)

Final checks of `1d198c8` (`round-2t-v3`) by Claude Opus 5.5, Gemini 4 Neon and DeepSeek V4.1
Flash: all three accept with low follow-ups; every earlier high and medium finding is fixed, no
new high finding. Their medium and low findings are listed in the known issues. Coordinator
follow-up: the development test suite clears `MUSTERTROL_PRE_PUSH` so a pre-push `make check`
in this repository passes (DeepSeek medium); the copied checks page no longer says cleanup drops
non-standard PDF Info keys (PDFs are never cleaned; the check does not read those keys); the
known-issues list drops items fixed in round 2t fix 2. Version `round-2t-v4`.
