# STD-32: Dependency trust

## Purpose

Choose the safest practical dependency path. Hashes prove integrity, not trust.
This applies to every language, tool, library, image and service, from any source.

## Levels

Activation level: **1**.

- **1 — first commit:** Use pinned, hash-locked dependencies and automatic transitive vulnerability scans in make check and CI; review maintenance of direct dependencies before recommending or changing them.
- **Later readiness:** 2: verify release provenance, licences and SBOM before shipping. 3: exercise isolated rebuilds and the scheduled local scan.

## Applies to

All profiles and stacks, including their build tools and updaters.

## Always

Pin versions and keep lockfiles with hashes. Automatically scan locks, including
transitives, in `make check` and CI. Updates are reviewable PRs with scan results.
Before suggesting, pinning or approving a direct dependency, read its own page
and releases. Quote deprecation/EOL/archived/feature-complete/successor notices,
latest release and date, open OSV/CVE findings and responses, security contact,
verification method and maintainers if visible. Recheck on updates and a local
schedule independent of forge bots. Missing facts are unknown, never clean.

## Never

No `curl | sh`, unpinned `latest`, global or sudo host installs, archived or
deprecated projects, npm install scripts enabled by default, obscure or
typosquat-looking packages. Archived or deprecated is automatic rejection.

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
enabled and unavailable features and reasons in an ADR. The scheduled local
scan is the baseline, with alertable not-run outcomes and no finding values.

## How checked

Lockfile scans and reviewed update PRs; source-backed maintenance ADRs; scheduled scan records distinguish pass, fail and not run. Missing scan evidence blocks readiness.

The current build's executed/unrun checks are in the check inventory. A written
standard is not evidence that a scanner, schedule or forge setting ran.

## Opt out

Owner-accepted ADR naming STD-32, exact scope, reason, compensating control,
review date and re-entry condition. An example is never an exemption.
