# 0023: Use native forge security in addition to local scans

Status: Accepted
Superseded-by: 0027

## Context

Forge and visibility are independent. Features vary by product, plan and version.
mustertrol has no remote and no hosted settings to enable at this build stage.

## Decision

At each kickoff read the chosen forge's current docs and record the actual plan,
visibility and installed version. Inventory dependency alerts/updates, secret
scanning/push protection, code/container scanning and scorecards. Enable what
is available; record unavailable controls and compensating local checks with
reasons. Local scheduled scans remain mandatory regardless of forge.

For mustertrol now: no hosted features enabled because no remote exists. Before
publication recheck GitHub public-repository capabilities and obtain owner
authorization for settings changes. No remote or API writes occur in this build.

## Rejected options

Assuming GitHub for every repo; assuming private means paid features are present;
replacing the baseline local scan with a hosted service.

## Consequences

The kickoff ADR is evidence of checked capabilities, not a claim settings exist.
On 2026-11-09 GitHub docs list dependency graph, SBOM export and Dependabot alerts
and updates for all plans, with some security features limited by visibility or
paid products. Plan/visibility must be checked for each control.

Source: [GitHub security features](https://docs.github.com/en/code-security/getting-started/github-security-features).
Other forge-specific verification is required when that forge is selected.

## Rollout note (2026-12-02)

The statements about this build's local-only state date to 2026-11-09.
mustertrol has been public on GitHub since 2026-12-01. The gate workflow,
CodeQL, Dependabot, secret scanning, push protection and private vulnerability
reporting were verified on 2026-12-02. [ADR 0053](0053-github-ci-and-native-security.md)
records the rollout and its scope. Kickoff still checks the chosen forge's
capabilities for each new repository.
