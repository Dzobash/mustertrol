# Round-2j validation

Historical record for `34a6a65`. Later review found the mirror could omit commits;
its history passes do not establish complete coverage. The mirror is replaced
by [ADR 0037](../adr/0037-direct-personal-history-and-ignore-entries.md).

Builder: GPT-6.1-Sol (OpenAI), 2026-11-28. Base: `5b8938b`.
All files containing privacy values in this work are temporary synthetic
fixtures. No real personal-pattern file was accessed, created or converted.
No download, host installation, container operation, push or forge write ran.
History mirrors use only local file transport, without a checkout or network.

## L1: Ignore metadata

The existing round-2i binary reports the pinned v1.10.1 version. It was reused
only in scratch repositories. Archive/signature re-verification and arm64
execution are NOT RUN; no artifact was fetched again.

Real checks confirmed that both ignore filenames cannot suppress personal
worktree findings, that ignore-file bytes are still scanned and original names
appear in findings, and that a clean sample passes with an ignore file present.
A personal history finding listed in the source ignore file is found in a
local mirror. Clean personal history also passes with ignore metadata present.
Doubles additionally cover non-branch refs and unchanged source status/content.

The secret adapter keeps its earlier behavior. A broader real fixture exposed
its existing directory-fingerprint limitation: copied snapshots have temporary
absolute paths. That attempted absolute worktree suppression failed, and is
not counted as a pass. The guide now uses upstream inline comments for reviewed
worktree false positives and exact commit fingerprints for history. With those
suppression routes, a synthetic token fixture passes the full sample check,
history scan and first-push hook. Personal scans honor neither route.
No secret rule, pin or Git configuration isolation flag changed.

## L2 and L5: User helper

Synthetic tests inject normal visible input and local offers. They verify
the privacy notice and Enter pause, input/output terminal checks before any
interview or file access, count-only closing summaries, each fixed refusal,
path/value withholding in refusals, private permissions and race-safe saves.
The real entry point also refuses redirected streams without touching a file.
An interactive terminal interview with a person is NOT RUN. No real local
identity or personal pattern is offered, displayed or stored by these tests.

## L3 and L4: Results and regressions

The real first-push path reports an executed personal history finding as FAIL.
An unavailable command remains NOT RUN in offline tests.

In-memory mutations are caught for removing the personal inline-allow flag,
accepting extra keywords/allowlists fields and bypassing the second changed-file
check. Original functions are restored without editing tracked source.
The late-change test preserves the concurrent update and removes temporary files.
No scanner command passes `--trust-local-git-config`.

## Gates and limits

The offline suite (115 tests) and full development gate with an explicit
scanner double pass; the latter proves wiring, not real root secret detection. Real scanner
results above belong to scratch copies only. The development real-scanner gate
stops at deliberately missing synthetic rules; subsequent stages are NOT RUN
through that invocation. No failing installed hook was bypassed.

Manifest version is round-2j-v1. The example fixed files match template bytes
and modes; the sample counts remain 37–39 files before Git metadata and ignored
artifacts. The copied AGENTS skeleton is below 150 lines. Design, container
runner and audit files are unchanged.

Real-owner scans, full dependency inventory/reachability analysis, signatures,
arm64, v2, full Python style lint, external links/anchors, hosted CI, measured
real kickoff, macOS, Windows, live deployment and restore checks are NOT RUN.
Independent review of the final commit follows; author tests are not review.
