# 0053: Run the gate and code scanning on GitHub

Status: Accepted (owner, 2026-12-01: option A)
Superseded-by: 0056, 0059

## Context

[ADR 0020](0020-no-spend-build.md) kept the build free of hosted CI, and
[ADR 0023](0023-forge-native-security.md) enabled no forge features because no
remote existed. It required a recheck of GitHub public-repository capabilities
before publication. The repository is now public on GitHub with no workflows,
so `make check` and the tests run only on the owner's machine.

The code is 84 Python files using only the standard library. They run
subprocesses, unpack archives and parse PDF, Office and image files from
untrusted repositories, so static security analysis is relevant even without
third-party Python packages.

### GitHub documentation read 2026-12-01

- [Security features](https://docs.github.com/en/code-security/getting-started/github-security-features):
  secret scanning, push protection and code scanning are "Available for public
  repositories by default"; dependency graph and Dependabot are "Available for
  all GitHub plans."
- [CodeQL default setup](https://docs.github.com/en/code-security/code-scanning/enabling-code-scanning/configuring-default-setup-for-code-scanning):
  Python "does not currently require special configuration"; eligibility needs
  Actions enabled and a public repository. It is configured in settings with
  generated configuration. Its triggers are not stated on that page; a note
  about disabling "the weekly schedule" after six months without pushes and
  pull requests suggests push, pull-request and weekly runs. This is inferred,
  not quoted; confirm it in the first runs after switching it on.
- [Actions billing](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions):
  "The use of standard GitHub-hosted runners is free" in public repositories;
  larger runners are billed.
- [Actions hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions):
  "Pin actions to a full-length commit SHA"; "Avoid using the
  `pull_request_target` workflow trigger if it's not necessary"; CodeQL "can
  scan and detect potentially vulnerable GitHub Actions workflows"; Dependabot
  "will not create alerts for actions pinned to SHA values", while version
  updates still open pull requests for new action releases.
- [Dependabot options](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference):
  `github-actions` is listed as an ecosystem, and "For GitHub Actions, use the
  value `/`". The ecosystem table was read only through a summary, so its
  column meanings are unconfirmed; the first Dependabot run confirms the
  configuration.

### Repository settings read through the API, 2026-12-01

Enabled: secret scanning, push protection, Dependabot alerts, Dependabot
security updates, private vulnerability reporting, Actions (all actions
allowed, SHA pinning not required). Disabled: non-provider secret patterns,
secret validity checks. CodeQL default setup: not configured (Python detected).
`main` has no branch protection.

Note (2026-12-02, [ADR 0056](0056-squash-only-prs-with-title-check.md)):
"`main` has no branch protection" above is superseded in stated scope: a
pull request is required, merging is squash-only with a Conventional title
equal to one branch commit's subject, and the owner applies and verifies
those settings.

### Inventory items without a hosted control here

ADR 0023 also names container scanning and scorecards. This repository ships
no container image and no workflow builds one, so container scanning has
nothing to scan; the audited runner in ADR 0026 stays local. OpenSSF Scorecard
would be a further third-party action and is not part of option A; it needs
its own maintenance check and owner decision.

## Decision

The owner chose option A on 2026-12-01. `.github/workflows/check.yml` and
`.github/dependabot.yml` implement it. CodeQL default setup is a repository
setting, switched on separately after this commit is reviewed. Branch
protection for `main` stays the owner's separate choice.

Merge commits on `main` must keep Conventional subjects, because the history
check reads every subject; edit GitHub's default "Merge pull request" title
(for example `chore: merge ...`) or rebase-merge. Dependabot uses the `ci`
prefix for the same reason.

Note (2026-12-02, [ADR 0056](0056-squash-only-prs-with-title-check.md)):
"Merge commits on `main` must keep Conventional subjects ... or
rebase-merge" above is superseded in stated scope: merging is squash-only,
the pull request title (a Conventional subject equal to one branch commit's
subject) is the default squash commit subject, and the branch commit messages
are the default body (kept unedited by the merger). Dependabot keeps the `ci`
prefix.

A pull request run checks GitHub's merge candidate, so the gate judges the tree
that merging would produce even when `main` has moved. Only the synthetic merge
commit's subject is replaced, with `chore: merge candidate for CI`; the tree
and every real commit subject stay as they are.

Note (2026-12-03, [ADR 0059](0059-head-bound-merge-command.md)): the subject
replacement above is superseded in stated scope. CI now keeps GitHub's merge
candidate unmodified and lints the event's base and head instead, so the
tested commit is the one GitHub built.

CI uses the Python version pinned in `mise.toml` (ADR 0003), installed by
`actions/setup-python` and checked before the gate runs, not the runner
image's own Python.

### actions/checkout maintenance check, 2026-12-01

- [Repository](https://github.com/actions/checkout): not archived; no
  deprecation, EOL or successor notice. The README says "right now we are not
  taking contributions" and "We will still provide security updates for this
  project".
- [Releases](https://github.com/actions/checkout/releases): v7.0.1,
  2026-07-20, latest and not a pre-release. v7.0.0 blocks fork pull-request
  checkout under `pull_request_target` and `workflow_run`. Older majors got
  backport releases the same day.
- [Advisories](https://github.com/actions/checkout/security/advisories):
  "There aren't any published security advisories." Reports go through the
  GitHub Security Bug Bounty or private vulnerability reporting.
- Release commits carry GitHub's verified signature. Maintainers visible on
  releases: aiqiaoy, ericsciple, yaananth.
- Pinned to `3d3c42e5aac5ba805825da76410c181273ba90b1`, the commit the
  `v7.0.1` tag resolves to through the repository's own API. The README
  recommends `contents: read`; the workflow also sets
  `persist-credentials: false`.
- `SECURITY.md` on `main` returned 503, then 404; not read.
- OSV: `POST https://api.osv.dev/v1/query` with package `actions/checkout`,
  ecosystem `GitHub Actions`, returned no vulnerabilities (`{}`) on
  2026-12-01. The same query for `tj-actions/changed-files` returned
  GHSA-mcph-m25j-8j63 and GHSA-mrrh-fwg8-r2c3, showing the query works.

### actions/setup-python maintenance check, 2026-12-01

- [Repository](https://github.com/actions/setup-python): not archived; no
  deprecation, EOL or successor notice.
- [Releases](https://github.com/actions/setup-python/releases): v7.1.0,
  2026-10-22, latest and not a pre-release. v7.0.0 removed the `pip-install`
  input and end-of-life Python versions; v6 moved to node24.
- [Advisories](https://github.com/actions/setup-python/security/advisories):
  "There aren't any published security advisories". The same OSV API query
  for `actions/setup-python` returned no vulnerabilities (`{}`).
  Reports go through private vulnerability reporting.
- Release commits carry GitHub's verified signature. Release authors include
  v-priya-kinthali and v-HarithaVattikuti.
- Pinned to `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`, the commit the
  `v7.1.0` tag resolves to through the repository's own API. Python 3.14.10
  for Ubuntu 24.04 x64 is listed in the `actions/python-versions` manifest
  that the action downloads from.

### Option A (recommended): gate workflow plus CodeQL default setup

- Turn on CodeQL default setup for Python and Actions in settings. No file.
- Add one workflow on `pull_request` and pushes to `main`, never
  `pull_request_target`, with `permissions: contents: read`, full history
  (`fetch-depth: 0`) and every action pinned to a full commit SHA. It runs
  `make scanner`, then `make check` with the repository-local scanner on `PATH`
  so the template samples find it.
- CI gets no personal patterns and no secrets. It supplies an empty pattern
  file outside the checkout, so tier 2 warns on every run and personal checks
  stay on the owner's machine (see [privacy.md](../reference/privacy.md)).
- Add Dependabot version updates for the `github-actions` ecosystem, so the
  SHA pins get update pull requests.
- Optional: protect `main` and require the gate check before merge.

Cost: free on standard runners; one small workflow and one `dependabot.yml` to
maintain; about 5–10 minutes per run; each action needs the maintenance check
in AGENTS.md before pinning. Exit: delete the two files and switch CodeQL off.

### Option B: CodeQL default setup only

Settings only, no files. Catches Python and workflow security patterns but no
tests or gate run on pull requests. Cost: none. Exit: switch it off.

### Option C: keep local-only checks

Record the current settings and change nothing. Every check depends on the
owner running `make check` before merging. Cost: none now; the risk that a
merge skips the gate stays.

## Rejected options

- Giving CI the owner's real personal patterns as a secret: fork pull requests
  must never get them, and the scanner already runs locally with them.
- `pull_request_target` to reach secrets: GitHub advises against it, and no
  secret is needed.
- Python style or type checkers (ruff, mypy) in this ADR: each is a new
  third-party tool that needs its own maintenance check and decision. The gap
  stays recorded in known issues.

## Consequences

Under A or B, CodeQL findings appear in the Security tab and need triage.
Under A, a run proves only what synthetic and empty patterns can prove; it
never replaces the owner-run personal scan. The Betterleaks binary is
hash-pinned by hand and is not covered by Dependabot. The new push-time check
in ADR 0051 is a local hook; CI does not replace it.

## Note (2026-12-01, rollout and final review follow-ups)

Rollout, with the owner's authorization:

- The CI files reached `main` through #3; the `check` job passed there.
- CodeQL default setup now covers Python and Actions. Alert 1 (clear-text
  storage in a test helper that writes synthetic secrets to a temporary
  directory) was dismissed as "used in tests".
- `main` is protected. The `check` run from the GitHub Actions app must
  pass, the branch must be up to date, admins are included, and force-pushes
  and deletion are blocked. No approving review is required, because the
  owner is the only maintainer.
- Default merge commits now use the pull request title and body, so a
  Conventional PR title gives a Conventional merge subject. Two earlier
  merges with GitHub's default subject were renamed (same tree and parents)
  and force-pushed with the owner's approval. For the second, the force-push
  block was lifted for that push only and then restored.
- Note (2026-12-02, [ADR 0056](0056-squash-only-prs-with-title-check.md)): the
  default-merge subject handling in the previous bullet is superseded in
  stated scope by squash-only merging with the pull request title as the
  default commit subject and branch commit messages as the default body (kept
  unedited by the merger); its rename-and-force-push precedent stays the
  recorded recovery route for a bad subject already on `main`.
- Merged head branches are deleted automatically.

Follow-ups from the final review of `01fa327`:

- Invalid workflow YAML: `make check` does not parse YAML, and adding a parser
  would add a third-party dependency. An invalid workflow cannot report the
  required `check` run, and branch protection then blocks the merge. That is
  the guard, so no parser is added.
- A passing pull request run covers the merge candidate at that time. The
  required up-to-date branch makes a pull request re-run against the newest
  `main` before it can merge.
- CodeQL default setup does not analyse pull requests from forks. Their code
  is analysed on `main` after merge; the `check` gate still runs on them,
  without secrets.

## Note (2026-12-03, real-scanner CI wiring and Python 3.11 sample job)

Issue #24 extended `.github/workflows/check.yml` without adding new
third-party actions (both jobs reuse the SHA-pinned `actions/checkout` and
`actions/setup-python` commits recorded above):

- The `check` job continues to use the exact Python version pinned in
  `mise.toml` for the full development gate (`make check`), now also
  exporting `HISTORY_REAL_SCANNER` to `.tools/betterleaks/betterleaks` so
  real-scanner unit probes execute and any skipped test fails the gate.
- A second job, `samples-python-3-11`, installs Python 3.11 via
  `actions/setup-python` and runs `tools/template_samples.py` (with
  `-X warn_default_encoding -W error::EncodingWarning`) to verify the lowest
  Python release line promised in `KICKOFF.md`, qualifying the single-Python
  description in the Decision section above.
- The `check` job remains the required status check on `main`; adding
  `samples-python-3-11` as a required check stays the owner's repository
  setting choice.
