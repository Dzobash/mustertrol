# Lightweight threat model

| Asset / threat | Boundary / mitigation | Residual risk |
| --- | --- | --- |
| Private source sent to an AI service | Named provider/endpoint allowlist; no clone or credentials for disallowed tools | Settings files cannot control a human opening an app |
| Transitive bootstrap dependencies | Digest-pinned base, hashed lockfile, hardened local container | Hashes prove identity, not that code is safe |
| Host or target modified by generator | Read-only template, one writable target, no network by default, non-root | A malicious generator can modify the target |
| Secrets / personal data committed | Tier-1 scanner; external tier-2 literals; redacted diagnostics | Patterns can be incomplete or stale |
| Production affected by automation | No production credentials; isolated disposable runners | Isolation needs live verification |
| Bad template update | Clean branch, skip owner files, conflict check and exact-commit review | Human conflict resolution can lose intent |

Before release, record the disclosure route, licence, tool-image scan and real
forge capabilities. No live infrastructure result is implied by this model.
