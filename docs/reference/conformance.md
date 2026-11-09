# mustertrol conformance boundaries

This is a maturity-1 development repository. `make check` proves its listed
automated checks; human standards still require review. No generated consumer,
release, live forge or deployed infrastructure is claimed. Standards 12–14,
16–17, 20 and 25 activate at level 2; 26 at level 3; accessibility checks in 30
activate at level 2. Their level-1 duty is to record applicability.

| Standards | Current evidence / boundary |
| --- | --- |
| 01 | The template emits CLI check results; no running application logs or collector |
| 02–04 | Diátaxis docs, ADRs, stable CORE/PRIV/REV/GEN/SUP requirements and glossary |
| 05–06 | Privacy-init refuses overwrites; missing/redacted/privacy and wrapper boundary regressions |
| 07–08 | Unit/negative tests plus real local image build/runtime; unrun checks listed |
| 09 | Wrapper narrows generator arguments; owner authorizes writes/publication; no production credentials |
| 10 | Digest/snapshot/hashed-wheel lock; SBOM, vulnerabilities and licences still block release |
| 11 | Conventional Commit history, changelog and known issues; no forge issues yet |
| 12–14, 16–17, 20, 26 | Local template has no deployed service or irreplaceable runtime state; ADR 0020 defines the current build boundary |
| 15, 18 | One make gate, pre-commit config, tool pins; hook install and broader pin-drift enforcement remain unverified |
| 19 | Threat table names assets, boundaries and residual risks |
| 21 | Owner and builder/reviewer roles; no CODEOWNERS identity or forge enforcement invented |
| 22 | Update approach decided; Renovate config and scheduling belong to the unshipped generator/CI milestones |
| 23 | No stored credentials or secret values; future lifecycle/OIDC requires installed-forge tests |
| 24 | ADR 0020 authorizes a local no-spend build; no cloud budget or alert invented |
| 25 | In-tree gate and documented settings checklist; Scorecard and live settings checks inactive/unrun |
| 27 | Conventional Commits; exact-commit review required before any push; no push authorized |
| 28 | Three-tier scanner and redaction tests; heuristics and ignored design reference boundary documented |
| 29 | File-ownership/update plan; no template or round-trip test shipped yet |
| 30–31 | Licence, mustertrol identity and disclosure contact Proposed; no public UI or brand assets created |

This is evidence for the automated foundation and catalogue, not a blanket
claim that the complete template specification is implemented. Missing consumer
controls must be completed before the corresponding milestone is claimed.
