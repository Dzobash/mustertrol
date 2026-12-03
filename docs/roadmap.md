# Roadmap

mustertrol's work is planned in seven sequential GitHub milestones; `0.1.0` is
released at the sixth, and the seventh holds work after `0.1.0`.
The milestones, their issues and their open or closed state live on GitHub;
this page records the order, the goal of each milestone and when it is done.
Open work is tracked in issues, not in the reference pages: see
[known issues](reference/known-issues.md) for limits users can hit today and
[history](reference/history-index.md) for the round records.

Rules that apply to all milestones:

- Milestones are sequential, and no issue depends on an issue in a later
  milestone. Per-release milestones under STD-11 begin after `0.1.0`.
- Priority means urgency: P0 is correctness or a prerequisite to start first,
  P1 is needed to finish its milestone, P2 is optional for its milestone.
- `backlog` issues have no milestone. Scanner findings that are not a
  correctness or security defect wait there (see the scope guard below).
- A milestone is done when every issue in it is closed (completed, or closed
  as *not planned* with a recorded reason) and its goal holds. No issue stays
  open in a milestone without a recorded decision, per
  [CONTRIBUTING](../CONTRIBUTING.md#milestones).

## Milestones

### 1. Cleanup & Stabilization

**Goal:** The repository states only true facts, and consumer files carry no
mustertrol-specific leftovers.

**Done when:** every issue of the milestone is closed: stale forge, scanner and
publication claims
([#5](https://github.com/Dzobash/mustertrol/issues/5)), dead code, text
encoding and mustertrol-specific names in consumer files
([#6](https://github.com/Dzobash/mustertrol/issues/6)), one canonical tools
tree with verified copies
([#7](https://github.com/Dzobash/mustertrol/issues/7)), the container runner
decision ([#8](https://github.com/Dzobash/mustertrol/issues/8)) and the
ignore-rule fixes ([#9](https://github.com/Dzobash/mustertrol/issues/9)).

### 2. Process & Memory

**Goal:** mustertrol runs its own way of working: one version scheme,
protected squash-only PRs, a deterministic merge, issues and a roadmap as
memory, scanner work gated by a check, and a decision log any model can read.

**Done when:** every issue of the milestone is closed: SemVer
([#10](https://github.com/Dzobash/mustertrol/issues/10)), required pull
requests with squash-only merges
([#11](https://github.com/Dzobash/mustertrol/issues/11)), the head-bound
`make merge` ([#12](https://github.com/Dzobash/mustertrol/issues/12)),
CONTRIBUTING, issue forms, PR template and releasing guide
([#13](https://github.com/Dzobash/mustertrol/issues/13)), open work moved into
issues, this roadmap and the known-issues page
([#14](https://github.com/Dzobash/mustertrol/issues/14)), the scanner scope
guard and triage rule ([#15](https://github.com/Dzobash/mustertrol/issues/15))
and machine-readable ADR headers
([#16](https://github.com/Dzobash/mustertrol/issues/16)).

### 3. Standards & Guardrails

**Goal:** The template hands on the full process through short task-ordered
instructions, a closed answer schema, a twelve-standard floor and
tool-enforced boundaries.

**Done when:** every issue of the milestone is closed: the forge and workflow
applicability table ([#17](https://github.com/Dzobash/mustertrol/issues/17)),
twelve required starters within a volume budget
([#18](https://github.com/Dzobash/mustertrol/issues/18)), the task-ordered
template `AGENTS.md` ([#19](https://github.com/Dzobash/mustertrol/issues/19)),
the closed `project.json` schema
([#20](https://github.com/Dzobash/mustertrol/issues/20)), the cross-tool
command-permission policy
([#21](https://github.com/Dzobash/mustertrol/issues/21)), repository layout
and naming conventions
([#22](https://github.com/Dzobash/mustertrol/issues/22)) and the extended AI
tool adapters ([#23](https://github.com/Dzobash/mustertrol/issues/23)).

### 4. Deterministic Verification

**Goal:** Every claim a round or review relies on is backed by a check that
fails on regression; skips and untested support claims surface as NOT RUN.

**Done when:** every issue of the milestone is closed: CI that is honest about
skipped tests and supported versions
([#24](https://github.com/Dzobash/mustertrol/issues/24)), offline anchor and
table checks ([#25](https://github.com/Dzobash/mustertrol/issues/25)), every
imposed duty traced to a requirement ID and a failing fixture
([#26](https://github.com/Dzobash/mustertrol/issues/26)) and the read-only
verifier for generated repositories
([#27](https://github.com/Dzobash/mustertrol/issues/27)).

### 5. Kickoff & Template Packaging

**Goal:** A human or any model can get the template, check readiness with one
command, run a short resumable kickoff that applies files deterministically,
and receive the full process files their forge needs.

**Done when:** every issue of the milestone is closed: fixed and tailored
process files selected by forge and workflow
([#28](https://github.com/Dzobash/mustertrol/issues/28)), GitHub workflow
files with enforced invariants
([#29](https://github.com/Dzobash/mustertrol/issues/29)), the stdlib apply
command ([#30](https://github.com/Dzobash/mustertrol/issues/30)), the slim
resumable KICKOFF ([#31](https://github.com/Dzobash/mustertrol/issues/31)),
the day-one path and entry points
([#32](https://github.com/Dzobash/mustertrol/issues/32)), the tool-neutral
prompt pack ([#33](https://github.com/Dzobash/mustertrol/issues/33)), the
update rehearsal ([#34](https://github.com/Dzobash/mustertrol/issues/34)) and
linked scanner internals
([#50](https://github.com/Dzobash/mustertrol/issues/50)).

### 6. Proof & Release 0.1.0

**Goal:** mustertrol follows its own pattern, a hosted kickoff is proven end
to end, and the exact verified revision is released as `0.1.0`.

**Done when:** every issue of the milestone is closed: mustertrol is its own
kickoff record ([#35](https://github.com/Dzobash/mustertrol/issues/35)), the
hosted kickoff trial in a scratch repository has run
([#36](https://github.com/Dzobash/mustertrol/issues/36)) and `0.1.0` is
released from the verified revision
([#37](https://github.com/Dzobash/mustertrol/issues/37)).

### 7. After 0.1.0

**Goal:** The released template is proven with a real user and a real update to
a later revision.

**Done when:** the owner's real-user kickoff and update trial has run and its
result is recorded
([#38](https://github.com/Dzobash/mustertrol/issues/38)).

## Backlog

`backlog` issues have no milestone. They hold the scanner findings and
decisions that no roadmap milestone needs; each is listed in
[known issues](reference/known-issues.md) while it is open.

## Scanner scope guard

This repeats the guard of issue
[#15](https://github.com/Dzobash/mustertrol/issues/15). Until #15 lands,
[ADR 0043](adr/0043-scan-copy-canary-and-scanner-stop.md) and `AGENTS.md`
govern scanner work. The guard exists because prose alone failed: about 80
commits followed ADR 0043's scanner stop.

- **Frozen scanner paths** are the scanner, privacy, metadata and history
  tools in the root, template and example tool trees. Changes are allowed only
  for a correctness or security defect that blocks a roadmap issue or a
  kickoff, a high-severity finding, or a silent whole-tier pass.
- **Control-plane paths** are `.github/workflows/scope-guard.yml`,
  `tools/scope_guard.py`, `tools/merge_pr.py` and `Makefile`. Changes are
  allowed for defects and for other work tracked in an open non-`backlog`
  issue, always with the owner's approval.
- Both lists are exact repository-relative paths kept in one place in
  `tools/scope_guard.py`. `tools/check.py` is explicitly not frozen.
- An exception is a `Scope-Exception: #<n>` line naming an open issue without
  `backlog` that carries the owner's `Scope-Approved:` comment for every
  changed guarded path (a frozen scanner path also needs the `bug` label), or
  a `Scope-Exception: private-report` line confirmed by an owner comment that
  names the current head SHA. A `backlog` issue cannot back an exception until
  its label is removed.
- A review finding blocks only if the current issue introduced it or it lies
  inside the issue's scope, or it is high severity or a silent pass. Every
  other finding becomes an issue. Security findings go through private
  reporting ([SECURITY](../SECURITY.md)), never a public issue.
