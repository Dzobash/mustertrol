# Lightweight threat model

| Asset / threat | Boundary / mitigation | Residual risk |
| --- | --- | --- |
| Private source sent to AI | Per-repository recipient allowlist and explicit tool mapping | Files cannot prevent unauthorized cloning or a human opening an app |
| Bad generated checks | Fixed manifest files copied byte for byte; assembly regression tests | Tailored checks still need review and meaningful negative tests |
| Owner presets becoming public rules | Fixed tree isolated from development/personal choices | Human review must inspect content, not just paths |
| Secrets / personal data committed | Pinned scanner with isolated personal rules; metadata-only diagnostics | Missing tools block; patterns and heuristics can be incomplete |
| Production affected | Scope, autonomy and separate merge choice; no production credentials | Written policy alone does not prove enforcement |
| Bad update | Version/commit/answers recorded; fixed-file version guard and [accepted update guide](../adr/0044-reviewed-template-updates.md) require reviewed branch changes | Real update trial and round-trip update tests NOT RUN; older copies need candidate comparisons in [UPDATING.md](../../UPDATING.md) |
| Development containers | Audited runner and explicit per-operation owner approvals | Known G1 and live platform limits remain; no consumer runner ships |

Mustertrol's licence is [MIT](../../LICENSE); its private disclosure route is
recorded in [SECURITY.md](../../SECURITY.md). Publication still needs the
owner's explicit authorization. Enabling private reporting and real forge
capability verification remain NOT RUN. New repositories choose their own
licence and contact. Test doubles establish wiring, never scanner efficacy or
live runtime enforcement. The real external privacy file is never read by AI.
