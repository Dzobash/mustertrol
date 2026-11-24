# Lightweight threat model

| Asset / threat | Boundary / mitigation | Residual risk |
| --- | --- | --- |
| Private source sent to AI | Per-repository recipient allowlist and explicit tool mapping | Files cannot prevent unauthorized cloning or a human opening an app |
| Bad generated checks | Fixed manifest files copied byte for byte; assembly regression tests | Tailored checks still need review and meaningful negative tests |
| Owner presets becoming public rules | Fixed tree isolated from development/personal choices | Human review must inspect content, not just paths |
| Secrets / personal data committed | Pinned scanner with isolated personal rules; metadata-only diagnostics | Missing tools block; patterns and heuristics can be incomplete |
| Production affected | Scope, autonomy and separate merge choice; no production credentials | Written policy alone does not prove enforcement |
| Bad update | Version/answers recorded; later changes proposed on a reviewed branch | Update guide and round-trip tests are deferred |
| Development containers | Audited runner and explicit per-operation owner approvals | Known G1 and live platform limits remain; no consumer runner ships |

Licence, disclosure route and real forge capability verification still block
publication claims. Test doubles establish wiring, never scanner efficacy or
live runtime enforcement. The real external privacy file is never read by AI.
