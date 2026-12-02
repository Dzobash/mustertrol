# Standards playbook

Generated from `standards.json`; edit metadata and standard documents together.

```text
standard outcome --> optional patterns --> owner ADR --> repository evidence
```

Levels: 1 at first commit; 2 before release/deploy; 3 before others rely on it.
Seven starter standards are active; all others are available, activated only by user ADR.
Human checks are named, never disguised as automated passes.

## [STD-01: Structured logging](standards/01-structured-logging.md)

Starter status: **active**.

Activation level: **1**.

Use OpenTelemetry conventions, fixed messages and values as named attributes; log decisions with their reason to stdout, backend-neutral. Applies wherever the repository produces something that runs; outputs with nothing that runs are not applicable. Every log record is one line of key-value pairs that can be represented as JSON without loss; JSON is the form for machine readers.

2: Check the attribute reference against emitted keys and OTel conventions. 3: verify collector behavior and retention.

**Evidence:** Human log-contract review and chosen-language tests for fixed messages, named attributes, decision reasons and stdout. Outputs with nothing that runs record not applicable.

## [STD-02: Documentation](standards/02-documentation.md)

Starter status: **available**.

Activation level: **1**.

Keep plain Markdown in Diátaxis groups; add a text diagram when it explains a flow.

2: Add deployable runbooks, architecture, inventory and change procedures. 3: exercise them with another operator.

**Evidence:** Formatting and local link targets automatically; document usefulness and diagram applicability reviewed by a human.

## [STD-03: Architecture decisions](standards/03-architecture-decisions.md)

Starter status: **active**.

Activation level: **1**.

Record one decision per ADR with context, alternatives, consequences and status; unresolved choices remain Proposed.

2: supersede changed decisions without rewriting history. 3: review opt-outs on their review dates.

**Evidence:** ADR section/status check planned; human checks immutable intent, ownership and alternatives.

## [STD-04: Stable requirements](standards/04-stable-requirements.md)

Starter status: **available**.

Activation level: **1**.

Use stable IDs, RFC 2119 obligations and a glossary; withdraw IDs rather than reusing them.

2: trace changed IDs through commits, automated checks and manual cases. 3: audit trace coverage.

**Evidence:** Human ID/trace review at L1; trace-index automation can check links at L2.

## [STD-05: Last known good](standards/05-last-known-good.md)

Starter status: **available**.

Activation level: **1**.

For each write boundary, state validation and the safe behavior when validation fails.

2: prove invalid input causes no write and preserves the running version. 3: test recovery under partial failure.

**Evidence:** Human write-boundary review at L1; negative regression tests at L2.

## [STD-06: Regression evidence](standards/06-regression-evidence.md)

Starter status: **available**.

Activation level: **1**.

A fix MUST include a check that fails without it, or an ADR explaining why automation is infeasible.

2: highest-risk faults need integration evidence. 3: production signals protect critical failure modes.

**Evidence:** Review requires reproduction and before/after result; privacy tests demonstrate this in mustertrol.

## [STD-07: Layered testing](standards/07-layered-testing.md)

Starter status: **available**.

Activation level: **1**.

Document unit, integration and manual boundaries; use fakes where reality is unavailable; state unrun checks.

2: set justified coverage floors and risk-ordered manual cases with run records. 3: validate realistic failure/recovery.

**Evidence:** Local test runner plus human strategy/run-record review; no coverage target invented by the template.

## [STD-08: Change verification](standards/08-change-verification.md)

Starter status: **available**.

Activation level: **1**.

Run the smoke set and checks for affected requirement IDs; record what was not tested.

2: retain reproducible run records per candidate. 3: validate rollback and recovery with operations owners.

**Evidence:** Human change-to-requirement mapping plus smoke command output.

## [STD-09: Audited risky actions](standards/09-audited-risky-actions.md)

Starter status: **available**.

Activation level: **1**.

List risky actions and route them through one reviewed entry point with allowlists; no production credentials for agents.

2: validate arguments and retain redacted audit records. 3: test break-glass paths and credential boundaries.

**Evidence:** Policy review at L1; negative argument/audit tests at L2; live authorization checks at L3.

## [STD-10: Supply chain](standards/10-supply-chain.md)

Starter status: **available**.

Activation level: **1**.

Pin tools and dependencies; document licences/provenance and the path for updates. No unaudited host Python bootstrap.

2: block known vulnerabilities by an ADR-reviewed policy; produce checksums, SBOM and signed provenance. 3: verify promoted artifact evidence.

**Evidence:** Pins/hashed bootstrap lock inspected at L1; SBOM, vulnerability and licence tools before release. Hashes alone do not establish safety.

## [STD-11: Change and maintenance process](standards/11-change-and-maintenance-process.md)

Starter status: **available**.

Activation level: **1**.

Track bug/backlog/upstream issue types, known issues and an Unreleased changelog; separate core logic from I/O. Upstream workarounds need a tested ADR exception with owner and removal condition.

2: apply SemVer to released software/modules; infrastructure changelog describes system changes. 3: maintain support/EOL policy.

**Evidence:** History/Conventional Commit check plus human issue/changelog and architecture review. Forge issue automation comes later.

## [STD-12: Reliability targets](standards/12-reliability-targets.md)

Starter status: **available**.

Activation level: **2**.

Record applicability and identify the important user journeys; no invented SLO.

2: express SLOs as requirements, measure them and define an error budget. 3: use budget policy to govern changes.

**Evidence:** L1 human applicability review; L2 measurement query and alert fixtures; L3 budget review.

## [STD-13: Alerts as code](standards/13-alerts-as-code.md)

Starter status: **available**.

Activation level: **2**.

Record whether the repository owns operational alerts.

2: each alert names a requirement and runbook; keep rules in version control. 3: exercise notification and runbook.

**Evidence:** Human applicability review; rule lint/fixtures and link checks before deployment; live notification test later.

## [STD-14: Tested restores](standards/14-tested-restores.md)

Starter status: **available**.

Activation level: **2**.

Inventory irreplaceable state and identify whether backup/restore applies.

2: define RPO/RTO requirements and record a real restore test. 3: repeat on schedule and test loss of the normal control plane.

**Evidence:** Human state inventory; restore run record with exact version, RPO/RTO measurements and untested limits. No backup counts from configuration alone.

## [STD-15: Policy as code](standards/15-policy-as-code.md)

Starter status: **active**.

Activation level: **1**.

One make check entry point; failures do not become warnings without an ADR. Keep a check inventory with manual boundaries.

2: enforce higher-level checks before release/deploy. 3: audit exceptions and enforcement drift.

**Evidence:** Gate command, hook/CI command equality, drift checks and meaningful negative tests.

## [STD-16: Build once](standards/16-build-once.md)

Starter status: **available**.

Activation level: **2**.

Document which artifacts or plans will be promoted, or why this does not apply.

2: promote one artifact digest; infrastructure applies the saved reviewed plan without re-planning. 3: verify provenance across environments.

**Evidence:** Human artifact-flow review; deploy pipeline/digest or plan checks before deployment.

## [STD-17: Drift detection](standards/17-drift-detection.md)

Starter status: **available**.

Activation level: **2**.

Identify external state and the owner of drift checks, or record non-applicability.

2: schedule safe read-only comparisons and route findings. 3: test drift detection and avoid automatic destructive reconciliation.

**Evidence:** Human scope review, then scheduled check and injected disposable drift test.

## [STD-18: Pinned tooling](standards/18-pinned-tooling.md)

Starter status: **available**.

Activation level: **1**.

Pin tool versions in mise.toml; fail loudly when a required tool is unavailable.

2: verify lockfiles, checksums and reproducible outputs. 3: periodically test clean-machine bootstrap.

**Evidence:** Exact scanner version check; human review of pins; broad tool drift automation is project-specific.

## [STD-19: Threat model](standards/19-threat-model.md)

Starter status: **available**.

Activation level: **1**.

Keep a lightweight asset/threat/mitigation/residual-risk table. Update decisions through ADRs.

2: verify critical credential and data boundaries. 3: review model after incidents and major trust changes.

**Evidence:** Human threat-model review; automated negative boundary tests where possible.

## [STD-20: Incident process](standards/20-incident-process.md)

Starter status: **available**.

Activation level: **2**.

State whether this repository has an operational incident responsibility.

2: define severity, roles, communication and blameless review; actions become issues. 3: exercise and improve the process.

**Evidence:** Human applicability and process review; exercise records and issue links later.

## [STD-21: Code ownership](standards/21-code-ownership.md)

Starter status: **available**.

Activation level: **1**.

Name ownership roles without inventing people; select the forge-specific CODEOWNERS location/syntax.

2: validate ownership coverage on the installed forge. 3: enforce reviews when two or more humans can supply them.

**Evidence:** Human role review at L1; live forge ownership/enforcement test at L2/3. A file existing is not proof.

## [STD-22: Dependency maintenance](standards/22-dependency-maintenance.md)

Starter status: **available**.

Activation level: **1**.

Choose a forge-appropriate update bot and group changes for review; track EOL of languages, infra and the updater.

2: verify bot scheduling and restricted credentials. 3: define response times for security/EOL updates.

**Evidence:** Human bot/config review; scheduled dry-run in an isolated environment before claiming it works.

## [STD-23: Secret lifecycle](standards/23-secret-lifecycle.md)

Starter status: **available**.

Activation level: **1**.

Keep secrets out of git; inventory secret purpose/owner role and planned lifecycle without values.

2: expiry and rotation runbook for each secret; use OIDC only where installed forge capability is verified. 3: exercise rotation and revocation.

**Evidence:** Betterleaks secret findings block the level-1 gate. Before operational use, review the lifecycle and run real non-production tests for rotation and any OIDC in use.

## [STD-24: Cost control](standards/24-cost-control.md)

Starter status: **available**.

Activation level: **1**.

Record a budget decision, including no spend when appropriate.

2: alert before exceeding a budget; include retention and egress. 3: review actuals and exercise alerts.

**Evidence:** Human budget ADR at L1; alert fixture and bill/export review at L2/3.

## [STD-25: Repository security posture](standards/25-repository-security-posture.md)

Starter status: **available**.

Activation level: **2**.

List applicable repository security controls and their evidence limits.

2: advisory OpenSSF Scorecard only for public GitHub; use in-tree equivalent checks elsewhere. 3: review exceptions and settings drift.

**Evidence:** Human L1 checklist. Scorecard is advisory and forge/visibility gated; settings API/live enforcement checks later.

## [STD-26: Game days](standards/26-game-days.md)

Starter status: **available**.

Activation level: **3**.

Identify whether there is a deployed system and who may authorize exercises.

2: propose isolated failure scenarios and abort conditions. 3: exercise runbooks in test, record findings and follow-up issues.

**Evidence:** Human applicability at L1; authorized test-environment records at L3. Never run against production by default.

## [STD-27: Delivery workflow](standards/27-delivery-workflow.md)

Starter status: **available**.

Activation level: **1**.

Follow the chosen autonomy and branch/merge workflow; use Conventional Commits and small coherent changes. Review timing is a separate kickoff choice.

2: use pull requests only with a forge and follow the chosen merge method. 3: audit review records and protections.

**Evidence:** Commit history lint; human verification of the chosen workflow. Advisory files cannot guarantee enforcement.

## [STD-28: Privacy](standards/28-privacy.md)

Starter status: **active**.

Activation level: **1**.

Enforce secret scanning and external personal-pattern scanning; missing fails, empty warns; real site values outside ADR paths block public/warn private.

2: review completeness and encrypted inventory flows. 3: test sync/recovery of private pattern storage without exposing it.

**Evidence:** Pinned secret scanner plus isolated personal rules and tier-3 heuristics; regression tests and human review for coverage gaps.

## [STD-29: Template lifecycle](standards/29-template-lifecycle.md)

Starter status: **available**.

Activation level: **1**.

Record template revision and file ownership; updates are separate reviewed changes with explicit skip paths.

2: test update/owner-file survival and conflicts per release. 3: track template lag and migrations.

**Evidence:** Human ownership plan; record template version and answers; no automated update route is shipped.

## [STD-30: Accessible public interfaces](standards/30-accessible-public-interfaces.md)

Starter status: **available**.

Activation level: **2**.

Record whether there is a public UI and capture content/asset provenance.

2: public UI accessibility checks and retention/data-protection inventory. 3: exercise critical flows with users.

**Evidence:** Human L1 applicability/licence review; axe/pa11y or equivalent measured checks selected per repo at L2.

## [STD-31: Visual identity](standards/31-visual-identity.md)

Starter status: **available**.

Activation level: **1**.

Ask now/later/never for a public face; do not generate a brand without exploration and an owner ADR.

2: brand guide, grid, semantic palette, measured WCAG ratios, licensed typeface, clear space/minimum size/donts; self-contained outlined SVG, fixed PNGs, 16 px drawing and social preview. 3: verify consistent use.

**Evidence:** Human direction/ADR review at L1; SVG safety/source-vs-PNG/contrast/font-licence checks in the optional module (not yet implemented).

## [STD-32: Dependency trust](standards/32-dependency-trust.md)

Starter status: **active**.

Activation level: **1**.

Pin tools and dependencies, keep applicable hashed locks and scan transitives; check direct dependency maintenance before recommendation or change.

2: verify release provenance, licences and SBOM before shipping. 3: exercise isolated rebuilds and the chosen scheduled scan.

**Evidence:** Version checks, lockfile scans and source-backed maintenance ADRs. Missing evidence is NOT RUN, never a pass.

## [STD-33: Independent review](standards/33-independent-review.md)

Starter status: **active**.

Activation level: **1**.

Every change is reviewed by someone other than its author on an exact commit. Use a different allowed provider when available, otherwise a fresh session without prior chat, recorded as weaker. Amend only a local commit neither pushed nor reviewed. After review or push, fixes need a new commit and review.

2: retain release evidence with its limits. 3: audit evidence and unresolved gaps.

**Evidence:** Human record: reviewer, provider, SHA, findings, executed and unrun checks. Timing and reviewer count follow confirmed answers.

## [STD-34: Honest check results](standards/34-honest-check-results.md)

Starter status: **active**.

Activation level: **1**.

Report executed checks as PASS or FAIL; unavailable or unexecuted checks are NOT RUN. Never weaken a refusal or claim runtime evidence from static checks.

2: retain release evidence with its limits. 3: audit evidence and unresolved gaps.

**Evidence:** Human evidence review plus negative tests proving missing prerequisites refuse success.
