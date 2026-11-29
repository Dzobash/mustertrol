# STD-32: Dependency trust

## Purpose

Choose the safest practical dependency path. Hashes prove integrity, not trust.
This applies to every language, tool, library, image and service, from any source.

## Levels

Starter status: **active**.

Activation level: **1**.

- **1 — first commit:** Pin tools and dependencies, keep applicable hashed locks and scan transitives; check direct dependency maintenance before recommendation or change.
- **Later readiness:** 2: verify release provenance, licences and SBOM before shipping. 3: exercise isolated rebuilds and the chosen scheduled scan.

## Applies to

All profiles, including their build tools and updaters.

## Always

Pin versions and keep lockfiles with hashes. Automatically scan locks, including
transitives, in `make check` and CI. Updates are reviewable changes with scan results; PRs require a forge.
Before suggesting, pinning or approving a direct dependency, read its own page
and releases. Quote deprecation/EOL/archived/feature-complete/successor notices,
latest release and date, open OSV/CVE findings and responses, security contact,
verification method and maintainers if visible. Recheck on updates and the chosen scan schedule. Missing facts are unknown, never clean.

## Never

Never use, run or offer `curl | sh`, unpinned `latest`, archived or deprecated projects,
npm install scripts enabled by default, or obscure or typosquat-looking packages
to anyone. Archived or deprecated is automatic rejection. Agents never run
global or sudo host installs. Offer `sudo`, `apt` or global installs only as
user-run commands after the maintenance check.

## Judgement scaled to risk

Normal application libraries may use their package manager under the always
rules. Host tools prefer a locally built isolated container from a pinned
Containerfile, then a signed distro package, then a signed upstream release.
Record the path in an ADR. Secrets and production tools need stricter review,
fewer dependencies where practical, digest pins and owner discussion. Fewer
dependencies is a tie-breaker, never a gate. No fixed release-age threshold:
discuss every other maintenance flag with the owner and record the decision.

Hosted forges must use available native security/dependency tooling as well.
At kickoff check current forge docs for the actual plan/visibility and record
enabled and unavailable features and reasons in an ADR. Choose a schedule at kickoff: none, forge job where available, or a user-operated
local scanner. With no forge, native controls are not applicable. Missing scans
are never reported as passes.

## How checked

Version checks, lockfile scans and source-backed maintenance ADRs. Missing evidence is NOT RUN, never a pass.

The current build's executed/unrun checks are in the check inventory. A written
standard is not evidence that a scanner, schedule or forge setting ran.

## Opt out

Owner-accepted ADR naming STD-32, exact scope, reason, compensating control,
review date and re-entry condition. An example is never an exemption.
