# Round-2o text-scan and scope validation

Part C builder: GPT-6.1-Sol (OpenAI), 2026-11-29. Branch:
`feat/round-2o-skip-fix`. Base: coordinator merge `a645aac`, combining part A
`980ba40` and part B `c91574d`. Scanner pin remains Betterleaks v1.10.1.
All rules and values used for probes are synthetic and temporary. Every test/run
sets `PROJECT_PRIVACY_FILE` to a temporary synthetic file; global/system Git
configuration is disabled and Git identities are supplied by fixtures. No real
personal-pattern file or real helper local-value source was accessed. No download,
install, engine operation, real remote push or forge write ran.

## Implementation provenance

Part A was built by GPT-6.1-Sol (OpenAI). Its test/fix pairs are:

| Item | Test commit | Fix commit |
| --- | --- | --- |
| S1: message padding, lines and dismissals | `c035633` | `4c93abe` |
| S2: encoding header refusal | `4354313` | `a522933` |
| S3: independent personal safeguards and permissions | `9375596` | `0f4c2ff` |
| S4: embedded mergetag messages and scopes | `b46bdfc` | `da1f6ce` |
| S5: one bounded Git object reader | `1d5c79e` | `2f12f1f` |
| S6: update-pair regression and one ignore refusal | `21130ff` | `644a3a9` |

`980ba40` made the message regressions independently runnable, asserted exact
padding bytes and tested missing batch support. Part A's report records both
local-ID-only deduplication mutations and eight personal safeguard/permission
mutations caught. Those mutation experiments are quoted from part A, not rerun
by part C; their regression tests run in the combined gate.

Part B was started by Muse Wonder 1.0 (`86c25fe`, `c6a7acc`, `d6b3f72`) and
finished by Gemini 4 Neon (`1992351`, `c91574d`). The coordinator's supplied report
records Git-text padding in both tiers, original-line mapping, private translated
worktree ignores, basename preference, leading-zero entries not dismissing,
unsafe ignore-input refusal and personal-scan isolation. These are relayed
part-B results; the independent part-C probes below recheck detection and
ordinary dismissal behavior on the merged code.

Part C's `89eb90b` shares `scanner.PADDING_LINE` with the message adapter. The
two ignore translators remain separate to preserve their distinct path mapping,
parsing and failure behavior. The documentation/version commit adds
[ADR 0041](../adr/0041-pad-scanner-text-inputs.md), updates current guides and
records this inventory. ADR 0040 retains its historical decision text and gains
a dated correction pointing to the amendment. No other scanner logic changes
in part C.

## Checks rerun by part C

The full development `make check` passes with the reused real scanner on PATH
and a blank synthetic rules file: 206 tests, OK with six opt-in real-binary tests
skipped. This exercises formatting/local targets, instruction imports, privacy,
Conventional Commit history, catalogue, sample assembly, bytes/modes and unit
regressions. Blank rules warn and protect no real identity. Some unit and sample
checks deliberately use scanner/fake-engine doubles; they prove adapter wiring,
not detection or live container behavior.

The six opt-in message tests were then explicitly enabled and all passed with
the reused real executable, real Git and disposable repositories. Their cases
cover every opening below in commit and annotated-tag messages, a message of
exactly 262 bytes, real message-relative lines, both ignore basenames, correct
secret dismissal and wrong object/rule/line entries remaining findings. Mergetag
cases cover multiple embedded messages, manual/creation/update scopes, embedded
lines, commit identity, encoding refusal, out-of-scope headers and the documented
multi-message dismissal. These are fresh part-C executions, not only part-A claims.

Fresh real-binary worktree probes use runtime-generated tokens and synthetic
personal rules in disposable repositories:

| Case | Fresh part-C result |
| --- | --- |
| SQLite, MZ, PDF, PostScript, BZh, ar, MSCF, Cr24, ZIP | Both tiers find the value with the original file and line |
| `ustar` at byte 257 | Both tiers find the value with the original line |
| Exactly 262 bytes, with `ustar` in the signature position | Both tiers find the value on original line 1 |
| Plain text, CRLF, no final newline | Both tiers find the value on original line 2 |
| Empty file | Both tiers pass |
| NUL-containing SQLite-like binary | Copy is byte-unchanged; raw upstream and adapter runs agree, retaining the skip in both tiers |
| Correct original-line secret ignore, either basename | Secret finding dismissed; personal finding remains |
| Wrong file, rule, line or a leading-zero line | Secret finding remains |
| Both ignore basenames present | Preferred `.betterleaksignore` determines dismissal |
| Personal-rule ignore entry | Personal preflight refuses it |

Fresh real-binary notes probes put a token and synthetic personal value only in
a Git note. Both tiers find the note patch in manual, creation and notes-ref
update scopes. A branch-only update passes because it does not add notes refs.
The probes assert that source values never reach adapter output.

All fixed example copies retain template bytes and modes, including tools and
the copied checks page. The development, template and example tool copies are
byte-equal. The copied AGENTS remains 137 lines. The manifest and example answer
version are `round-2o-v1`; no fixed-file entry, answer key or dependency pin is added.

## Timings quoted from part reports

These timings were not rerun by part C and are not performance promises.

| Measurement | Before | After | Provenance |
| --- | --- | --- | --- |
| Message scan, same 5,000 synthetic commits | 17.551 s | 0.979 s | Part A; one measured run per version, reused real binary |
| Development `make check`, best of three | 23.79 s at `ca40bc3` | 27.10 s at `c91574d` | Coordinator-relayed part-B report; most extra cost is its 20 tests |

## Changed fixed files to copy again

These are fixed target names in generated repositories. Compare their current
`template/files/` bytes and modes against the specified historical commits.
Copying this list does not authorize overwriting tailored files or accessing
external personal rules. The inventories were recomputed by part C from Git
objects versus current fixed files, including additions.

| Fixed target | Since 2k (`bd87c78`) | Since 2l (`dcfa551`) | Since 2m (`e1f9bee`) | Since 2n (`ca40bc3`) |
| --- | --- | --- | --- | --- |
| `AGENTS.md` | Changed | Unchanged | Unchanged | Unchanged |
| `docs/reference/checks.md` | Changed | Changed | Changed | Changed |
| `tools/history_messages.py` | Added | Added | Added | Changed |
| `tools/history_scan.py` | Changed | Changed | Changed | Changed |
| `tools/privacy.py` | Changed | Unchanged | Unchanged | Unchanged |
| `tools/privacy_init.py` | Changed | Changed | Changed | Unchanged |
| `tools/privacy_rules.py` | Changed | Changed | Changed | Unchanged |
| `tools/scanner.py` | Changed | Changed | Changed | Changed |

Counts: **8 / 6 / 6 / 4** changed fixed targets, respectively. The new ADR,
this validation page, development guide/index, known issues and `KICKOFF.md` are
repository documentation, not added fixed template entries. The example's
`project.json` is tailored version metadata; the manifest is template metadata.
Design material, container runner and recipe files are unchanged.

## Scope and remaining limits

[ADR 0041](../adr/0041-pad-scanner-text-inputs.md) explains why private copies
receive 511 spaces plus a newline, how original-line secret ignores are
translated and why the translators remain separate. Worktree files with a NUL
in the first 8,000 bytes retain upstream binary handling and possible skips.
Messages with unsupported encoding, invalid UTF-8, NULs or oversized objects
stop as NOT RUN; a finding on padding fails closed. These checks do not prove
absence of sensitive data or remove the accepted upstream secret-filter limit.

Mergetag messages use the enclosing commit ID and embedded-message line. Their
secret dismissal applies to matching rule/line findings across all embedded
messages of that commit. Notes are scanned as patches when their refs are in
scope; branch-only updates do not add notes. Git identities and other non-identity
headers remain out of scope, apart from checking `encoding` for support.
`--batch-command` raises the Git minimum to 2.36; the
[Git release notes](https://raw.githubusercontent.com/git/git/v2.36.0/Documentation/RelNotes/2.36.0.txt)
record the introduction. Unavailable batch support stops as NOT RUN.

## NOT RUN

Real-owner scans/helper use; Git below 2.36; Git-generated signed mergetags
(hand-built Git objects were exercised); arm64, macOS and Windows; a new scanner
archive/signature verification or dependency vulnerability/licence scan; hosted
CI, real remote enforcement, live containers, deployment and restore; external
link availability/anchors and comprehensive Python style lint. Independent
reviews of the final exact commit follow this builder's checks. No local result
closes the container approval gate or authorizes publication.

## Dated correction, 2026-11-29

The opening-signature probes above did not cover ISO's deep fixed-offset check
or type/archive name skips. They are historical results, not evidence that all
Git-text inputs were scanned. [ADR 0042](../adr/0042-close-text-scan-skip-paths.md)
and [round-2p validation](round-2p-validation.md) correct the coverage claim,
record the fixes and retain archive-member, Git-binary and class (b) name limits.
