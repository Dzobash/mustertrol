# Changelog

Changes follow Keep a Changelog. The code and docs are [MIT licensed](LICENSE).
The source became public on GitHub on 2026-12-01. Releases will use SemVer
after the release process is approved. Publishing a release requires the
owner's explicit authorization.

## Unreleased

### Changed

- Add the owner's shared agent skills in `.agents/skills/`, with exact copies in
  `.claude/skills/`, and update Sections 1–8 of `AGENTS.md` and
  `.agents/routing.md` to the version that uses them (proposed ADR 0062).

- Reject nested repositories that hide protected rule folders. Worktrees under
  `.claude/worktrees/` remain supported.

- Cover tool settings folders in the instruction check. Entries there must be
  regular files, both on disk and in the Git index. Rules and skills that Git
  ignores now give a warning with their path.

- Check that agent skills have a linked index and identical Claude copies.
  Allow skill metadata before the title in both skill folders. Projects with
  only `.claude/skills/` must add matching originals and link the skill index.

- Take Sections 1–8 of `AGENTS.md` and all of `.agents/routing.md` from the
  owner's shared agent rules (proposed ADR 0062). Agents now check live quotas
  and spread work over the paid plans, reviewers come from a different model
  maker than every author, and risk sets the review depth. Rules that belong to
  this repository, including the scanner scope guard and the review-finding
  triage rule, moved unchanged to Section 9 and after it. This replaces the
  earlier model lists. Grok stays limited to public material, the owner's
  Cursor account with Privacy Mode on, and never an API key.

- Route Grok through T3 Code's `cursor` provider ("Grok Build") at
  `reasoning_effort: medium`, put the older `grok-4.6` and the unevaluated
  `composer-2.5` on the do-not-use list, record that Grok's data rules depend
  on account-based Privacy Mode, and correct which files Grok Build reads.

- Rewrite `AGENTS.md` with a fixed order of authority and add the model routing
  rules in `.agents/routing.md`. The instruction-drift check accepts that file
  only when `AGENTS.md` links it; the tier-3 scan exempts it for public vendor
  trailer addresses (ADR 0061).

- Scan personal history directly, reject only personal-rule ignore entries,
  remove mirror/unused adapter paths, and preserve hook NOT RUN results (ADR 0037).
- Refuse C0, DEL and C1 controls before local offers or rule storage; helper tests
  inject synthetic providers and never invoke the real local-value source.

- Preserve secret ignore-file behavior while personal scans isolate that metadata;
  use local mirrors for personal history (ADR 0035).
- Show privacy-helper input and offers in a private real terminal, retain count-only
  summaries, and report precise refusals and history failures (ADR 0036).

- Show template defaults, recorded answers and implicit AI choices before creation.
- Pin Betterleaks v1.10.1; use isolated personal rules and metadata-only output,
  with a user-run helper and first-branch-push history scanning (ADR 0034).

- Add a fixed rootless Podman runner candidate with limited build scopes,
  host-read runtime proof, shared worktree budget and audit ledger.
- Withdraw the generator wrapper, image, lock and obsolete creation/update docs
  under ADRs 0027–0029; use AI interview plus fixed manifest files instead.
  One bootstrap invocation passed on `404cc62`; peer review of `34d7c32`
  reported findings. Round-2d fixes passed one approved self-test on `7791522`;
  review of `4699606` leaves G1 open, explicitly deferred in round 2e. See the
  [current approval gate](AGENTS.md#container-boundary-round-2c) and ADR 0026's
  dated evidence; the gate remains open.

### Added

- Add a scanner scope guard and review-finding triage rule. The CI check
  flags unapproved guarded-path changes, and `make merge` rechecks owner
  approval before merging (ADR 0056, issue #15).

- GitHub Actions runs `make check` with an empty personal-pattern file. CodeQL
  covers Python and Actions, Dependabot checks for action updates, and GitHub
  private vulnerability reporting is enabled (ADR 0053).

- A separate fixed consumer tree, seven active starter standards, answer-based
  policy, commented privacy starter and stdlib sample assembly checks.

- Round 2 foundation, owner decisions as ADRs and human bootstrap documentation.
- A local quality gate and fail-closed privacy scanner.
- All 26 owner standards plus process/privacy/update/accessibility/identity standards.
- Machine-readable catalogue, generated overview drift checks and optional patterns.
- Kickoff discovery, cost/exit-cost comparisons, owner decisions and generation guardrails.
- Dependency trust and maintenance standard, forge security kickoff rule and local scan pattern.
- Instruction import/memory drift checks with negative tests and apptrol origins credit.
- Historical round-2b toolchain proposal with signature verification and vulnerability triage evidence (ADR 0025).
