# Round-2m history-gap validation

Builder: GPT-6.1-Sol (OpenAI), 2026-11-28. Base: `dcfa551`.
Branch: `feat/round-2m-history-gaps`. Git in the real probes is 2.56.1.
Only temporary synthetic rules, identities and values were used. Tests and
scratch runs use empty temporary homes and disable global Git settings.
The real personal-pattern file was never created, opened, filled or converted;
the helper's real local-value source was never called. No download, host install,
container operation, real remote push or forge write ran. No scanner command
passes `--trust-local-git-config`.

## Test-first commits and fixes

| Gap | Red test commit | Fix commit | Evidence |
| --- | --- | --- | --- |
| H1 | `7174540` | `9c8cd9b` | Real conflicting merge, resolution-only value absent from both tier commands; side-branch traversal retained |
| H2 | `0a4e5d3` | `70553b5` | Real CLI pre-push input wrongly passed a reset-away object and skipped an existing-branch add/remove history |

The H1 red gate ran 133 tests: the merge test failed in both tier subtests.
The H2 red gate ran 136 tests with the two intended assertion failures.
These commits deliberately preserve failing regressions at the owner's request;
no hook was installed or bypassed. Each fix restores the full gate. Final tests:
144 pass; full development `make check` passes with an explicit scanner double.
Double results establish wiring, not real detection. Commit subjects and model
trailers, fixed bytes/modes, manifest inventory and the 137-line copied AGENTS
file are checked. Design, container runner and audit files are unchanged.

The development gate with a deliberately missing synthetic external file stops
at `tier 2 NOT RUN: external pattern file missing; run make privacy-init`.
Its scanner and downstream stages are NOT RUN through that invocation; the
separate double-backed gate supplies evidence for those stages.

## Real pinned binary

The existing round-2i Betterleaks v1.10.1 executable was reused only on scratch
repositories; it was not downloaded or installed again. The adapter still
checks its reported version. Both tiers use the same history options.

- Evil merge: a random synthetic GitHub-style token and a personal host value,
  introduced in neither parent, are found once per tier with first-parent diffs.
  Baseline: neither is found. `-m` and `--diff-merges=separate`: two reports with
  the same commit/path. `--cc` and `-c`: neither found. `--remerge-diff`: found at
  the incorrect `b/sample.txt` path. First-parent-only walking is not selected.
- A side-branch value removed before the merge is found in both tiers. A value
  retained through the merge is reported at its original and merge commits,
  with distinct validated 12-digit hexadecimal commit IDs.
- `X:refs/heads/new` after resetting away X is refused with findings in both tiers.
- Existing branch add-then-remove history is refused in both tiers. A locally
  known remote commit excludes its old ancestry; an unknown remote does not.
- Multiple update ranges retain per-line exclusions. Mixed creation/update
  input scans all refs and every explicitly pushed ID, including unreferenced IDs.
- An unreferenced annotated tag object pointing to a commit is walked. A pushed
  blob stops as NOT RUN; it never passes unscanned. Unit tests also cover missing
  objects, malformed IDs, arbitrary ref text, SHA-256-shaped IDs and deletion-only
  input. Ref text is never passed into Git or scanner commands.
- Clean manual history passes. A clean assembled `round-2m-v1` sample passes
  `make check`, `make history-scan`, a creation pre-push and a no-new-commits
  update pre-push with the real binary.
- Commit-message-only and annotated-tag-message-only values pass both tiers.
  This confirms the documented limit, not coverage. No message-scanning fix is
  included in this round.

## Exact log options

Every row is supplied as one `--log-opts=<text>` argument, for both tiers:

| Run | Text (ID placeholders are validated full hexadecimal object IDs) |
| --- | --- |
| Manual | `--all --full-history --diff-merges=first-parent --` |
| Push with any new remote ref | `--all LOCAL_ID_1 LOCAL_ID_2 ... --full-history --diff-merges=first-parent --` |
| Update with locally available remote commit | `LOCAL_ID ^REMOTE_ID --full-history --diff-merges=first-parent --` |
| Update with unknown/non-commit remote object | `LOCAL_ID --full-history --diff-merges=first-parent --` |

Updates run separately per non-deletion input line; this avoids cross-line
exclusions. Deletion-only input invokes no history scanner. The final `--`
separates revisions from paths. Upstream supplies `git log -p -U0` before these
options. The diff option is not the traversal option `--first-parent`.

[ADR 0039](../adr/0039-merge-patches-and-pushed-objects.md) records the owner
choice, alternatives, Git 2.31 minimum, duplicate reports and performance costs.
The coordinator's 901-commit, 150-merge timings (best of three) were 0.29 s
before, 0.40 s with first-parent diffs and 0.45 s with `-m`; the builder did not
repeat that benchmark. An executed-history error/report double confirms NOT RUN
rather than PASS. Actual execution with Git older than 2.31 is NOT RUN: no older
binary was installed or downloaded.

## Fixed files to copy again

Paths below are targets relative to an existing generated repository. Compare
against the corresponding `template/files/` source, preserving bytes and modes;
these are fixed-file inventories, not permission to replace tailored files.
The manifest version and example answer version are now `round-2m-v1`. There
is no new answer key, dependency pin, scanner download or hook-file change.

| Fixed target | Since round-2k-v1 (`bd87c78`) | Since round-2l-v1 (`dcfa551`) |
| --- | --- | --- |
| `AGENTS.md` | Changed in 2l | Unchanged |
| `docs/reference/checks.md` | Changed | Changed |
| `tools/history_scan.py` | Changed | Changed |
| `tools/privacy.py` | Changed in 2l | Unchanged |
| `tools/privacy_init.py` | Changed in 2l | Unchanged |
| `tools/scanner.py` | Changed | Changed |

These lists were compared with Git diffs of the fixed tree against both exact
base commits. The example's selected fixed files remain byte/mode equal to the
template's. Tailored files, private values and the external rules file are not
part of this copy inventory.

## NOT RUN

Real-owner scans or helper use; the real-binary development gate beyond its
missing synthetic rules; older Git execution; the coordinator's timing benchmark;
archive/signature re-verification, arm64 and v2; complete dependency vulnerability,
licence and reachability scans; external links/anchors and full Python style lint;
hosted CI/enforcement; real kickoff timing; macOS, Windows, deployment and restore.
Independent review of the final exact commit follows the builder's checks.
