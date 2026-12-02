# 0033: Resolve the round-2i maintenance flag before pinning

Status: Superseded (maintenance checkpoint, 2026-11-24)
Superseded-by: 0034

## Context

The owner-confirmed round-2i brief authorizes moving to stable Betterleaks
v1.10.1, but requires stopping at a committed working point before pinning
if fresh maintenance research finds a new flag, including an open advisory.
This checkpoint records that stop. It changes no pin, scanner or privacy
behavior and supersedes no part of ADR 0031 or any other accepted decision.

### Fresh upstream evidence (read 2026-11-24)

- The [project page](https://github.com/betterleaks/betterleaks) is public and
  not marked archived. No project deprecation or EOL notice was observed.
  The [tagged v1 README](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/README.md)
  identifies the original Gitleaks developers as maintainers and Aikido
  Security as development supporter. These are upstream identities.
- The [releases](https://github.com/betterleaks/betterleaks/releases) and
  [v1.10.1 page](https://github.com/betterleaks/betterleaks/releases/tag/v1.10.1)
  identify v1.10.1 as latest stable, published 2026-11-12, with one changelog
  entry: the brotli update for CVE-2026-111497. The publisher is github-actions.
  The tagged [module file](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/go.mod)
  has brotli 1.2.7. v2 entries remain pre-releases; none is adopted here.
- The [security policy](https://github.com/betterleaks/betterleaks/security/policy)
  says: "Security updates are provided for the latest release only."
  Confidential reports go to the Zach address at Aikido on that page.
- The [advisory index](https://github.com/betterleaks/betterleaks/security/advisories)
  now lists [GHSA-93cv-92xc-php5](https://github.com/betterleaks/betterleaks/security/advisories/GHSA-93cv-92xc-php5),
  published 2026-11-18, high severity, with no known CVE. This advisory was
  absent from the brief. It describes command execution through attacker-set
  repository-local Git textconv configuration. **Affected: before v1.10.0;
  patched: v1.10.0.** Upstream's response is default isolation of local Git
  configuration. Its instructions retain that protection by omitting
  `--trust-local-git-config`. The [v1.10.0 release notes](https://github.com/betterleaks/betterleaks/releases/tag/v1.10.0)
  also describe that default. This is a new maintenance flag, not evidence
  that the current v1.10.0 or proposed v1.10.1 is affected under those defaults.
  Runtime reproduction and verification of the patch are NOT RUN.
- The [tagged release configuration](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/.goreleaser.yml)
  produces `checksums.txt` and signs it with a cosign Sigstore bundle.
  Release-page commit verification is not archive signature verification.
  Archive hashes were not retrieved or adopted; archive download, hash
  comparison and signature verification are NOT RUN after this stop.
- The [v1.10.1 default configuration](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/config/betterleaks.toml)
  still has the top-level expression `(?i)^true|false|null$`. The known
  detection limit and ADR 0031's re-check triggers remain. Whether the planned
  separate personal-rules run finds a value starting with `true` is NOT RUN.

This is a partial maintenance check stopped on new evidence, not dependency
approval. Rechecking the three earlier module alerts, a complete current
OSV/CVE inventory, binary inspection, configuration inheritance, minimal-rule
loading, v2 migration compatibility and real detection are NOT RUN here.
Nothing was downloaded or installed. The one permitted scanner download
remains unused; the real personal-pattern file was never accessed.

## Decision

Pending the owner's assessment of the newly published advisory. Do not infer
acceptance from its patched-version range. Keep the existing committed pin
and behavior while this decision is Proposed. Round 2h is complete; round 2i
steps 1 through 6 remain unimplemented after this maintenance stop.

## Options

1. Recommended: acknowledge the advisory's patched range and resume the
   planned v1.10.1 update after completing the maintenance check. No service
   fees or new implementation design; verification costs time. Switching
   later remains an ordinary reviewed pin update. Keep local Git isolation.
2. Defer round 2i for further upstream clarification or patch verification.
   No new tooling cost, but the personal-rules and history work waits and the
   older pin retains its recorded limits. Resuming costs a fresh check.
3. Request a separately scoped scanner/design evaluation. This adds research,
   compatibility tests and maintenance work; exit cost depends on the chosen
   scanner. No alternative dependency is recommended or approved here.

## Consequences

The stop does not introduce an advisory waiver, change accepted ADRs or
replace the two-run design. No scanner, helper or history target is added.
The next builder needs the owner's recorded decision and fresh maintenance
completion before pinning. Review should check the advisory's actual affected
range and this stop against the brief, without assuming a current exploit.
Local offline checks cannot establish scanner runtime behavior or patch safety.
