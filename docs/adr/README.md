# Architecture decisions

One decision per ADR: context, decision, rejected options and consequences.
Accepted decisions are immutable. Clarifying dated notes may be appended;
changed decisions get a new superseding ADR. Proposed is not permission.
Opt-outs name the standard, reason, owner role, compensating control and review
date. Sources in this directory record what was checked, not live capability.

## Header format

Every numbered ADR file `NNNN-slug.md` starts with a fixed, machine-readable
header: the `# NNNN: title` line, a blank line, a `Status:` line with one
keyword from {Proposed, Accepted, Superseded, Withdrawn} plus optional
parenthetical metadata, then optional `Supersedes:`, `Superseded-by:` and
`Amends:` lines listing comma-separated ADR numbers. Supersession links are
reciprocal: an ADR that `Supersedes:` another must appear in that ADR's
`Superseded-by:` line. An `Accepted` ADR with a `Superseded-by:` line is
superseded in stated scope and stays in force for the retained decisions; a
`Superseded` ADR is fully replaced. `Amends:` links are one-directional.
`tools/adr_index.py --check` validates the headers, this index, the ADR
references in project.json and the generated [decisions in
force](decisions-in-force.md) view; regenerate the view with
`tools/adr_index.py --write`.

Status note (2026-11-29, round 2s): references to Proposed licences in older
ADRs, including 0024, 0029, 0042 and 0043, record their earlier checkpoints.
Mustertrol's own licence and disclosure route are now Accepted in 0015 and
0019. Their publication-authorization boundaries remain. New projects still
choose their own licence and contact under 0048. Earlier accepted bodies are
retained unchanged. ADR 0043 was Proposed until its acceptance on 2026-11-29.

- [0001: Separate standards, patterns and choices](0001-three-content-kinds.md) — Superseded in stated scope by 0027; other decisions retained
- [0002: Compose core, one profile and stacks](0002-template-layers.md) — Superseded in stated scope by 0028 and 0029; other decisions retained
- [0003: Use make, mise and pre-commit](0003-quality-gate.md) — Superseded in stated scope by 0024 (hooks), 0029 (template tooling); other decisions retained
- [0004: Raise maturity explicitly](0004-maturity.md) — Superseded in stated scope by 0029 (starter activation only); other decisions retained
- [0005: Review every exact commit locally before push](0005-local-review.md) — Superseded in stated scope by 0027 (consumer timing only); other decisions retained
- [0006: Fail closed for missing personal patterns](0006-tier-two.md) — Superseded in stated scope by 0027 (starter/storage) and 0034 (format/initialization); other decisions retained
- [0007: Designate infrastructure data paths](0007-tier-three.md) — Accepted
- [0008: Allow AI data recipients separately from tools](0008-ai-recipients.md) — Accepted
- [0009: Ask where pipelines live](0009-pipeline-location.md) — Accepted
- [0010: Separate forge from visibility](0010-forges.md) — Superseded in stated scope by 0029 (v1 forge matrix); other decisions retained
- [0011: Review template updates as changes](0011-updates.md) — Superseded in stated scope by 0028 (update mechanism); other decisions retained
- [0012: Use forge-appropriate dependency automation](0012-dependency-updates.md) — Accepted
- [0013: Keep release evidence portable](0013-portable-artifacts.md) — Accepted
- [0014: Offer visual identity as an optional module](0014-visual-identity.md) — Superseded in stated scope by 0029 (v1 module delivery); other decisions retained
- [0015: Choose the source and asset licences](0015-licence.md) — Accepted; MIT for this template's code and docs; publication still needs the owner
- [0016: Choose a mustertrol identity](0016-mustertrol-identity.md) — Superseded by 0050
- [0017: Keep supplied design material out of distribution](0017-implementation-boundary.md) — Accepted
- [0018: Run Copier in a hardened container](0018-container-bootstrap.md) — Superseded in stated scope by 0028 (creation); 0026 (development runner); other decisions retained
- [0019: Choose the disclosure route](0019-security-contact.md) — Accepted. Private reporting is enabled on GitHub (verified 2026-12-02).
- [0020: Keep this build free of infrastructure spend](0020-no-spend-build.md) — Accepted
- [0021: Apply risk-scaled dependency trust](0021-dependency-trust.md) — Superseded in stated scope by 0027 (consumer scheduled scan only); other decisions retained
- [0022: Keep rules only in AGENTS.md](0022-instruction-sources.md) — Accepted
- [0023: Use native forge security](0023-forge-native-security.md) — Superseded by 0027 for the consumer scheduled scan. 0053 records the GitHub rollout for mustertrol.
- [0024: Apply post-review owner decisions](0024-post-review-owner-decisions.md) — Superseded in stated scope by 0029 (template tooling only); other decisions retained
- [0025: Resolve candidate toolchain findings before adoption](0025-toolchain-maintenance-checkpoint.md) — Withdrawn (owner, 2026-12-02); historical proposal for the unadopted Copier candidate. See 0028 for creation and 0031 and 0034 for scanner decisions.
- [0026: Use audited rootless containers](0026-audited-containers.md) — Accepted decision; frozen by 0054 (revisit at 0.1.0); two source revisions passed live; round-2d reviewed at 4699606 with G1 remaining ([known issue](../reference/known-issues.md)); [approval gate](../how-to/containers.md)
- [0027: Separate four decision kinds](0027-four-decision-kinds.md) — Starter initialization superseded by 0034; other decisions retained
- [0028: Create repositories from fixed files and an interview](0028-ai-creation-route.md) — Accepted; the update-guide deferral is superseded by 0044
- [0029: Ship a small Linux-first version 1](0029-small-v1.md) — Starter count/membership superseded by 0030; other scope retained
- [0030: Keep structured logging in seven starter standards](0030-seven-starter-standards.md) — Applicability wording superseded by 0032; other decisions retained
- [0031: Use upstream Betterleaks v1.10.0 with its known detection limit](0031-betterleaks-new-maintenance-flag.md) — Pin superseded by 0034; known detection limit and update triggers retained
- [0032: Follow runtime output and omit the unused container answer](0032-runtime-applicability-and-container-choice.md) — Accepted
- [0033: Resolve the round-2i maintenance flag before pinning](0033-betterleaks-round-2i-maintenance-stop.md) — Resolved by 0034; historical maintenance stop
- [0034: Update Betterleaks and isolate personal rules](0034-betterleaks-v1-10-1-and-personal-rules.md) — Betterleaks v1.10.1 pin retained; personal ignore-file handling superseded by 0035; history scope amended by 0039; other decisions retained
- [0035: Keep secret suppressions out of personal scans](0035-personal-scans-ignore-secret-suppressions.md) — Mirror and personal-ignore handling superseded by 0037; other decisions retained
- [0036: Show privacy values in a user-only terminal interview](0036-visible-user-privacy-interview.md) — Interview choices extended by 0038; other decisions retained
- [0037: Scan personal history directly and reserve personal ignore IDs](0037-direct-personal-history-and-ignore-entries.md) — History scope amended by 0039; other decisions retained
- [0038: Choose personal values or blank rules inside the helper](0038-explicit-helper-rule-choices.md) — Empty-draft and case handling extended by 0040; other decisions retained
- [0039: Scan merge patches and pushed objects](0039-merge-patches-and-pushed-objects.md) — Message scope and creation batching amended by 0040; Git minimum raised to 2.36 by 0041; other decisions retained
- [0040: Scan scoped history message bodies](0040-scoped-history-message-bodies.md) — Text transport and scope amended by 0041; other decisions retained
- [0041: Pad scanner text inputs and preserve original lines](0041-pad-scanner-text-inputs.md) — Padding, names and message ignores amended by 0042; other decisions retained
- [0042: Close remaining text-scan skip paths](0042-close-text-scan-skip-paths.md) — ISO citation and small-archive sentence corrected 2026-11-29; decision retained
- [0043: Refuse a tier-1 pass when the scan copy is unread](0043-scan-copy-canary-and-scanner-stop.md) — Accepted (owner, 2026-11-29); scanner work stops here except high severity or a silent PASS
- [0044: Update repositories with a reviewed copy plan](0044-reviewed-template-updates.md) — Accepted (owner, 2026-11-29); records `template_commit` and the candidate-commit rule; supersedes only 0028's update-guide deferral
- [0045: Bump the template version when fixed files change](0045-template-version-scheme.md) — Superseded by 0055 for the version format and ordering rules; development-only version lock and history preservation retained
- [0046: Tailor gitignore and mise.toml](0046-tailored-gitignore-and-mise.md) — Accepted; `.gitignore` and `mise.toml` are tailored from `round-2s-v1`
- [0047: Keep a missing tool as NOT RUN and explain install routes](0047-missing-dependency-install-help.md) — Accepted; a missing tool stays NOT RUN unless the user accepts an ADR
- [0048: Recommend MIT and private security reporting for new repositories](0048-new-repository-licence.md) — Accepted; the user still chooses the licence and the contact
- [0049: Fail on photo and document metadata and offer cleanup](0049-photo-and-document-metadata.md) — Accepted; PDF cleanup library remains open
- [0050: A blueprint pattern-grid logo for mustertrol](0050-mustertrol-logo.md) — Accepted (owner, 2026-11-29); mark, wordmark and social preview
- [0051: Check pushed history for tier 3 and trust only the push target](0051-push-target-scope-and-history-tier-three.md) — Accepted (owner, 2026-11-30); amends 0049 scope and 0007; council note 2026-12-01: new branches check every pushed commit
- [0052: Exempt exact blobs already published](0052-exempt-exact-published-blobs.md) — Accepted (owner, 2026-12-01); `published_blobs` in project.json
- [0053: Run the gate and code scanning on GitHub](0053-github-ci-and-native-security.md) — Accepted (owner, 2026-12-01); option A: gate workflow, CodeQL default setup, Dependabot for actions; merge-method and protection follow-up superseded in stated scope by 0056; CI's candidate-subject rewrite superseded in stated scope by 0059
- [0054: Freeze the development container runner and keep public audit records](0054-freeze-container-runner-and-keep-audit-records.md) — Accepted (owner, 2026-12-02, full-auto: option b); amends 0026; runner frozen until 0.1.0; `.audit/` reviewed and kept tracked
- [0055: Version the template with SemVer](0055-semver-template-version.md) — Accepted (owner, 2026-12-02); supersedes 0045; SemVer `0.y.z` / `0.y.z-dev.<n>` starting at `0.1.0-dev.1`, tags `v<0.y.z>`, historical codenames kept in lock history
- [0056: Require pull requests and squash-only merges with a title check](0056-squash-only-prs-with-title-check.md) — Accepted (owner, 2026-12-02: issue #11); supersedes 0053 in stated scope; settings applied and verified 2026-12-03 (dated note in the ADR); CI-only title check; `make setup` ships the hooks
- [0059: Bind a merge to one reviewed head and one tested tree](0059-head-bound-merge-command.md) — Accepted (owner, 2026-12-03: issue #12); supersedes 0053 in stated scope; CI judges GitHub's candidate unmodified and records `tested-base`, `tested-head` and `tested-tree`; `make merge PR=<n> REVIEWED=<sha>` merges only that head onto that tree
- [0061: Allow public trailer addresses in the routing file](0061-routing-file-trailer-addresses.md) — Accepted (owner, 2026-12-05); tier-3 exemption for exactly `.agents/routing.md`
- [0062: Copy shared agent rules from one master repository](0062-shared-agent-rules-from-agentrol.md) — Accepted (owner, 2026-12-24); amends 0022
