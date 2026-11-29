# Round-2n messages and review-point validation

Builder: GPT-6.1-Sol (OpenAI), 2026-11-28. Base: `e1f9bee`.
Branch: `feat/round-2n-messages-and-review-points`. Scanner pin unchanged:
Betterleaks v1.10.1. Git 2.56.1. Synthetic values, temporary rules and empty
homes only; global/system Git configuration is disabled. No real personal file
was created, opened, filled or converted; no real local-value provider was called.
No download, host install, container operation, real remote push or forge write ran.

## Steps and commits

| Step | Test commit | Fix / outcome |
| --- | --- | --- |
| 1: Q1 | `fe5b81a` | `6c484a4` deletes the side ref; the walk-option counterexample loses the transient value |
| 2: Q2/Q3 | `e81c4ca` | Real shallow pre-push clone and valid-ID-plus-option tests; guard-removal experiments fail |
| 3: Q4 | `93b649d` | `e41e5af`: 500-ID creation batches, identical update pairs once |
| 4: Q5 | `f94b590` | `d7ef648`: report commit IDs lowercase only |
| 5: messages | `3377578` | `73394c7`: message-only Git fixtures fail before scoped extraction and directory scans |
| 6: P1 | `6c71db8` | `a35d012`: all proposed blank saves explain going without |
| 7: P2/P3 | `9846292` | `12db9b2`: early-race regression, singular wording, case-equivalent entries once |
| 8: pages/version | Final documentation commit | ADR 0040, current guides and this copy inventory; `round-2n-v1` |

Red commits intentionally preserve the requested failing regressions. Q2/Q3 and
P2 add coverage of existing guards; removing those guards causes assertion
failures. The red message tests cover commit-only, tag-only and nested-tag-only
values, merge messages, reset-away pushed commits, existing-branch new messages,
object/line output and secret-only dismissal. The corrected fixture suite has
163 tests, all passing. Full development `make check` passes with an explicit
scanner double. Tests/assembly, fixed bytes/modes, inventory, instructions,
formatting, local links, catalogue and commit subjects are checked by that gate.
Double execution proves wiring; the real-binary probes below prove selected
scanner behavior. Every model trailer is present. No installed hook was bypassed.

Four extra guard-removal probes end in assertion failures, without test errors:
Q2's pre-push shallow guard, Q3's per-revision guard, P2's first changed-file
check, and P1's explanation. Mutations run in memory or in a disposable fixture
copy; committed source files are not changed by them. The helper's real source
is guarded against accidental invocation in every helper test.

## Real binary, real Git, synthetic repositories

The existing round-2i executable was reused in scratch copies, without another
download. Both tiers found each case with the required object identity and
message-relative line: commit message, annotated tag, tag of a tag, merge-commit
message, reset-away pushed commit, and a new commit on an existing branch.
An update excludes messages in its known remote ancestry. Removing local tag
refs does not lose messages in the explicitly pushed nested-tag chain.

The secret fingerprint was tested through both `.betterleaksignore` and
`.gitleaksignore`: secret-only suppression works, the personal finding still
blocks, and blank personal rules then permit the verified secret suppression.
Personal IDs in ignore entries are refused in the synthetic regressions. Bodies
are stored under stable relative paths in private temporary files and removed
after findings as well as success. Reports never print message text.

A real stress push carried 5,001 distinct unreferenced commit IDs, then repeated
all input lines. It completed with eleven bounded patch scopes (22 tier runs),
not duplicate scans. Both real tiers found the message in the final object.
The regular 5,001-ID test uses SHA-256-shaped synthetic IDs and checks exact
coverage of every ID in both tiers with log arguments no larger than 65,536 bytes.

The real scanner finds both values after a 2 MiB message line with correct line
numbers. Regression tests cover empty bodies, invalid UTF-8, binary/NUL bodies
and objects over the 8 MiB bound: no silent PASS. Invalid or oversized input is
NOT RUN. Unknown reported message objects/lines are also refused. Git author,
committer and tagger fields are excluded by a synthetic regression. A tag-message secret ignore entry and excluded author/committer/tagger identities
were also confirmed with the real binary. The real
RE2 probe confirms sharp-s case variants match, while `SS` stays distinct.

A clean `round-2n-v1` assembled sample passes `make check`, `make history-scan`
and creation/update pre-push scans with the reused real binary. Its personal
rules are synthetic. The development gate with a deliberately missing synthetic
rules path still stops at `tier 2 NOT RUN`; its scanners and later stages are
NOT RUN through that invocation. The separate double gate covers those stages.

## Message transport and dismissal

Git raw-object headers are split from body bytes. Only UTF-8 body text reaches
0600 files under 0700 temporary directories, outside the repository. Config files
are separate. Empty bodies are valid empty input; binary/invalid UTF-8 text and
objects over 8 MiB stop as NOT RUN. No messages or scanner reports are written
into the repository. No author/committer/tagger fields are passed to the scanner.

Message enumeration uses the same commit revision sets as patch scans. Tag
objects are additionally enumerated from local refs for manual/creation scans
and followed from pushed tag objects for updates. Message objects are deduplicated.
Secret and personal messages are separate scanner directory runs; personal rules
remain isolated, with inline allowances disabled and ignore-entry preflight.

Exact output from a real-binary run on a synthetic commit:

```text
FAIL tier 2: personal-host-1 commit message c792a7cd8e87:3
```

A verified false secret uses the repository ignore file with
`commit-message/<full-ID>:<secret-rule-ID>:<message-line>` or
`tag-message/<full-ID>:<secret-rule-ID>:<message-line>`. The secret run gives that
repository folder to the pinned scanner's `--gitleaks-ignore-path`. The personal
run never loads those dismissals, and personal-ID entries fail preflight.
See [ADR 0040](../adr/0040-scoped-history-message-bodies.md) and the
[copied guide](../../template/files/docs/reference/checks.md) for scope and costs.

## Changed fixed files to copy again

Paths are fixed target names in a generated repository. Compare against
`template/files/`, preserving bytes and modes. These lists do not authorize
replacing tailored files or touching external personal rules. The manifest and
example answer version become `round-2n-v1`; no answer key or dependency pin is
added. The copied AGENTS remains 137 lines. The new message module is a fixed
manifest entry and is included in the byte/mode comparison.

| Fixed target | Since 2k (`bd87c78`) | Since 2l (`dcfa551`) | Since 2m (`e1f9bee`) |
| --- | --- | --- | --- |
| `AGENTS.md` | Changed in 2l | Unchanged | Unchanged |
| `docs/reference/checks.md` | Changed | Changed | Changed |
| `tools/history_messages.py` | Added | Added | Added |
| `tools/history_scan.py` | Changed | Changed | Changed |
| `tools/privacy.py` | Changed in 2l | Unchanged | Unchanged |
| `tools/privacy_init.py` | Changed | Changed | Changed |
| `tools/privacy_rules.py` | Changed | Changed | Changed |
| `tools/scanner.py` | Changed | Changed | Changed |

The fixed-file Git diff inventories contain 8, 6 and 6 paths respectively.
All selected example fixed files retain template bytes and modes. Design,
container runner and audit files are unchanged.

## NOT RUN

Real-owner scans and helper use; full real-binary development scans beyond the
missing synthetic rules; Git older than 2.31; the coordinator's timing benchmark;
archive/signature re-verification, arm64 and v2; SHA-256 repository execution in
this round (ID shapes are tested); complete dependency vulnerability/licence and
reachability scans; external links/anchors and full Python style lint; hosted CI,
real remote enforcement, measured kickoff, macOS, Windows, deployment and restore.
Independent reviews of the final exact commit follow the builder's checks.
