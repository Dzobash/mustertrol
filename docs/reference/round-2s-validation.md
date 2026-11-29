# Round-2s template and documentation validation

## Round-2s-v4 combined fixes (2026-11-29)

Merged by the coordinator (Claude Opus 5.5): Sol's code fixes
(`feat/round-2s-fixes-2`, recorded as `round-2s-v3` below) and Grok 4.7's
STD-32 wording fix (`feat/round-2s-fixes-2-wording`). STD-32 again forbids
using, running or offering any never-list route; agents never run global or
sudo host installs. The wording changed fixed files, so the combined tree is
**`round-2s-v4`** with a refreshed lock; `round-2s-v3` stays in the lock
history and is never reused. Since `b331448`, fixed targets `tools/check.py`,
`AGENTS.md` and `standards/32-dependency-trust.md` change; no modes change.
Test counts for the combined tree are in the merge commit and the delta
reviews.

## Round-2s-v3 code fixes (2026-11-29)

Builder: GPT-6.1-Sol (OpenAI), branch `feat/round-2s-fixes-2`, base `b331448`.
This branch addresses second-fix items 1, 3, 4 and 5. The coordinator split
item 2 (STD-32 wording) into another builder's branch. The template version
here is **`round-2s-v3`**; the lock describes this branch's fixed files. The
coordinator must refresh the lock for the combined tree after that wording
change. Earlier evidence below is historical.

Since `b331448`, only fixed target `tools/check.py` changes. Its example copy
is byte-equal; the shared required-ignore logic in the development tool is
byte-equal too. No executable modes, tailored starters, tool pins or
dependencies change. The example records the new template version.

The check now asks Git which parent directories are ignored. It visits every
other directory and checks its `.gitignore`, even when that file is ignored
or tracked. It never descends into ignored directories, including `.venv/`
and `node_modules/`. Real-Git regressions cover tracked and untracked files,
`*` followed by `!.env`, root-ignored and self-ignored ignore files, and
tracked ignore files beneath ignored parents. The directory test refuses
any attempted descent. It replaces the misleading scanned-inventory test.

Real-Git comparisons cover `![/.]env`, `![.-/]env`, `!sub/[.-/]env`,
`![[:.]env` and `![.[:foo]env`. Each exposes `.env` in Git and is refused by
the gate. Escaped slashes outside brackets remain path separators; escaped
slashes inside brackets remain class members. Both have real-Git fixtures.
NUL bytes in comments or patterns are named failures, including
in ignored nested ignore files. Assembled-gate cases require named failures
with no traceback. Six invalid-history fixtures exercise `check()` itself
and keep the lock unchanged. Deleting its history validation is caught by
all six. The new ignore regressions also reject the previous implementation.

Validation passes: **293 tests, OK (28 skipped)** without real-scanner opt-in;
**293 tests, OK (3 skipped)** with the supplied binary first on PATH and set
in `HISTORY_REAL_SCANNER`; real-binary **make check PASS**, including
**293 tests, OK (3 skipped)**. The version lock, diff checks and example
fixed-byte/mode comparisons pass. No `version_lock.py` production change is
needed for item 5. Four ignore regression tests reject `b331448`; deleting
the history validation is independently caught by the new history test.

All runs use one temporary folder, `TMPDIR`, synthetic `rules = []` at mode
0600 and isolated global/system Git config. The real binary is reused
unchanged; no scanner command disables its Git configuration isolation.
Negative fixtures print refusals; fake engines remain simulations.
No real personal rules are read. Independent delta review is pending.
T2-4, T2-5, G1 and the container approval gate stay open.

NOT RUN: repeat kickoff or real consumer update; real-owner privacy or helper
use; manual development history scan; signature re-verification; dependency
maintenance/vulnerability scans; external links; hosted CI/security;
case-insensitive filesystems and other platforms; containers, deployment,
restore and publication. No dependency or product choice is added.

## Round-2s-v2 fixes (2026-11-29)

Builder: GPT-6.1-Sol (OpenAI), branch `feat/round-2s-fixes`, base `5020f22`.
The template version at this checkpoint was **`round-2s-v2`**. All twelve
first-fix brief items were addressed. The v1 evidence below is historical.

Since `5020f22`, four fixed targets change: `AGENTS.md`,
`docs/reference/checks.md`, `standards/32-dependency-trust.md` and
`tools/check.py`. No executable modes change. The tailored `.gitignore`
starter adds `.env.*` and `!.env.example`; neither is a required line.
`mise.toml` and the scanner pin are unchanged. The example's tailored check
now reads pins from `mise.toml`; its duplicate JSON pin list is removed.
Copied checks.md is 101 lines; copied AGENTS.md is 129 lines.

Validation passes: **290 tests, OK (28 skipped)** without the real-scanner
opt-in; **290 tests, OK (3 skipped)** with the supplied binary first on PATH
and set in `HISTORY_REAL_SCANNER`; real-scanner **make check PASS**, including
**290 tests, OK (3 skipped)**. The lock, diff checks and example fixed-byte/mode
comparisons pass. Negative fixtures print refusals; fake engines are simulations.

Five selected ignore regressions reject the pre-fix implementation. Real Git
comparisons cover the reported parser cases. Assembled gates reject nested
ignore exceptions and malformed negations with file/line and no traceback.
D3 rejects both nested-emission and flat-guard-removal mutations. Lock tests
cover starter edits, reused names and symlinks. Its history is seeded with
all thirteen earlier names in local manifest history. Both the lock and sample
assembler limit symlink checks to `template/`.

All runs use one temporary folder, blank synthetic `rules = []` at mode 0600,
`TMPDIR`, isolated global/system Git config and the unchanged real binary.
No real personal rules are read. No new dependency or product choice is added.
Independent delta reviews are pending. T2-4, T2-5, G1 and the container gate
stay open. NOT RUN: repeat kickoff/real consumer update, real-owner privacy or
helper use, manual development history scan, signature re-verification,
dependency maintenance/vulnerability scans, external links, hosted CI/security,
cross-platform checks, containers, deployment, restore and publication.

## Round-2s-v1 evidence (historical)

Date: 2026-11-29. Part A/C builder: GPT-6.1-Sol (OpenAI).
Part B builder: Grok 4.7 (xAI). Branch: `feat/round-2s-template`.
Part C starts at coordinator merge `575152e`, combining `ba66d84` (A) and
`eb67436` (B). The template version is **`round-2s-v1`**.

### Scope and decisions

Part A adds the development-only version lock and its mutation tests,
permits extra catalogue activations while retaining the seven starters,
aligns the amend rule and model trailer, shortens copied logging instructions,
and tailors `.gitignore` and `mise.toml`. The check requires `__pycache__/`,
`*.pyc`, `.cache/`, `.env`, `.tmp/` and `.tools/`, and refuses later negations
that could re-include them. Missing dependencies stay failures as NOT RUN;
install help needs the user's OK for project-local installs. System-wide
installs are user-run; STD-32's never-list still applies.

Part B aligns the update guide and interview, flattens runtime sample logs
with a regression check, accepts ADRs 0043/0044, and records the owner's
decisions in ADRs 0015, 0019 and 0045–0048. Mustertrol is MIT; private
reporting is selected but not enabled or tested. New projects still choose
their licence and contact. Publication needs explicit owner authorization.

Part C corrects current status pages, adds historical status notes without
rewriting accepted ADR bodies, records the closed findings and remaining
limits, and links this evidence. No tool code, fixed source, manifest or
example changes in part C. No new dependency or implementation choice.

The merge changed no fixed source, manifest selection or lock after part A.
`python3 tools/version_lock.py` passes at `round-2s-v1`. The conditional
`--update` is therefore **NOT RUN (not needed)**; the existing lock is kept.
Its guard tests cover bytes, executable bit, source/target, conditions,
additions/removals, tailored selection, mismatched versions and update refusal.
The lock and its tool are development-only, never copied.

### Changed fixed files

Computed with `git diff --stat <base> HEAD -- template/files/` at merge
`575152e` and checked against the final part C tree, which changes no fixed
sources. These are paths relative to a generated repository.

| Fixed target | Since round 2q (`efcd530`) | Since round 2r (`3d71825`) |
| --- | --- | --- |
| `AGENTS.md` | Changed | Changed |
| `docs/reference/checks.md` | Changed | Unchanged |
| `docs/reference/scanner-details.md` | Added | Unchanged |
| `standards.json` | Changed | Changed |
| `standards/33-independent-review.md` | Changed | Changed |
| `tools/catalogue.py` | Changed | Changed |
| `tools/check.py` | Changed | Changed |

Counts: **7 / 5** changed or added fixed-source paths. Git's diffstat totals
are **525 insertions / 289 deletions** since `efcd530` and **134 insertions /
28 deletions** since `3d71825`. There are no executable-mode changes.
The manifest, version lock and this page are outside `template/files/` and
are not part of those counts.

`.gitignore` and `mise.toml` move from **fixed to tailored** in the manifest;
their starter bytes do not change, so they do not appear in the diffstat.
On update they stay the user's files: propose pin changes, preserve existing
ignore rules, and add required lines named by the gate. Do not replace or
delete them as dropped fixed files. The example retains tailored copies.
The fixed scanner version and hashes stay in `tools/scanner-pin.json`.

### Executed checks

The final part C tree runs `python3 -m unittest discover -s tests` twice:

- Without `HISTORY_REAL_SCANNER`: **278 tests, OK (28 skipped)**.
- With the supplied, unchanged Betterleaks v1.10.1 binary first on `PATH` and
  set in `HISTORY_REAL_SCANNER`: **278 tests, OK (3 skipped)**.

`make check` with the real binary and the same opt-in runs **278 tests, OK
(3 skipped)** and reports **PASS: make check at maturity 1**. Formatting,
local link targets, instruction imports, synthetic privacy tiers,
Conventional Commit subjects, catalogue consistency and sample assembly pass.
Negative fixtures deliberately print refusal output. Fake-engine tests are
simulations, not container operations.

Every run uses the single authorized temporary folder, with `TMPDIR` set
there, a synthetic `rules = []` file at mode 0600, and global/system Git
configuration disabled through `/dev/null`. No real personal values are
checked. The real binary is reused in place and never modified. No scanner
command disables Git configuration isolation.

The example regression compares every selected fixed file's bytes and modes
with the template and runs its program tests. Sample regressions cover
conditional imports and assembled gates. All example tools match the fixed
copies. Shared development tools match too; the existing development-specific
`check.py`, `catalogue.py` and `privacy.py` retain their separate roles. The
required-ignore logic in all three `check.py` copies is byte-equal.
Copied `AGENTS.md` is **127 lines**, below 150. Changed local links and their
heading targets are checked offline; no external URL is contacted.

### Remaining limits and NOT RUN

[Known issues](known-issues.md) closes template F1–F4, D1–D5, T2-2 and T2-3.
T2-4 (volume) stays open. The conservative ignore-negation check also remains:
it can refuse an ineffective exception under an ignored parent. Synthetic
probes reproduce `docs/` plus `!docs/.env` being refused even though Git
keeps the child ignored. **`!docs/.env.example` passes**, correcting the
earlier reported example. Remove ineffective exceptions and keep the six
required lines; broader support needs a reviewed change.

Independent review of this final commit follows the builder checks. Also
**NOT RUN**: a repeat kickoff or real consumer update/round-trip trial;
real-owner privacy scans or helper use; manual development `make history-scan`;
real push or remote hook timing; scanner download or archive/signature
re-verification; new maintenance review or full dependency vulnerability/licence
scans; external URL availability or comprehensive Markdown anchor/style lint;
Git below 2.36; arm64, macOS and Windows; hosted CI/native security and enabling
private reporting; containers, deployment, restore and publication.

G1 and the per-operation container approval gate remain open. Template F1/F2
are separate from the older container findings with the same labels. Existing
scanner limits remain accepted or open as recorded; no scanner implementation
changed in this part. Local checks establish no live runner, deployment or
production result.
