# Round 2t validation: photo and document metadata

Date: 2026-11-29. Version: `round-2t-v1`. Builder: GPT-6.1-Sol.
Base: coordinator merge `8fea5f0` of parts A, B1, B2 and D.

## Scope and regression evidence

Part C wires both metadata modules into the full current-file inventory and
adds cleanup, exact-path accepted-ADR exemptions, docs and the version lock.
The cleanup tool is standard-library only; it validates before writes, refuses
external paths/symlinks/non-regular files, backs up originals, replaces
atomically, re-checks and reports only removed kinds. Both Git hooks inherit
the metadata gate from `make check`. No hook is bypassed.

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
an XML root (after the prolog); PDF recognizes a starting header or a complete header line, retaining support
for prefixed PDFs without treating quoted source literals as documents.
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

## Limits and NOT RUN

Independent review of the final exact commit follows the builder checks.
NOT RUN: real-owner privacy/helper use, a new kickoff/usability trial,
real history cleanup, scanner download or new dependency maintenance review,
network/forge/CI/push checks, external links and comprehensive anchor/style
validation, real containers, macOS/Windows, deployments, restores and production.

Visible PDF/Office text is not compared with personal rules. PDF strip awaits
a maintenance-checked library and owner decision; video/audio and historical
metadata are outside this round. The T2-5 conservative ignore-negation class,
T2-4 volume concern and existing scanner limits remain. See
[known issues](known-issues.md#round-2t-metadata-coverage-limits).
No new dependency or policy choice beyond the brief is introduced. Backups
use private unique folders containing `original`; unchanged cleanup writes
nothing. Local static results establish no live runner or production result.
