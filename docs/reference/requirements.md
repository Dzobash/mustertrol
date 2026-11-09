# Requirements and glossary

RFC 2119 keywords express obligations. IDs are stable: withdraw, never reuse.
Trace changed IDs through commits, code/checks and manual records.

| ID | Requirement | Evidence |
| --- | --- | --- |
| CORE-001 | `make check` MUST be the same local, hook and CI gate | Makefile and pre-commit config; CI pending |
| PRIV-001 | Missing external tier-2 file MUST fail; hit values MUST NOT print | privacy tests |
| PRIV-002 | Public tier-3 values outside designated files MUST block; private MUST warn | privacy tests |
| REV-001 | Every push MUST have an exact-commit independent local review | human record, not yet automated |
| GEN-001 | Unresolved choices MUST NOT become silent defaults | kickoff and ADR review |
| SUP-001 | Primary generator MUST run from a hashed-lock, hardened container | Pending supply-chain rework; direct wrapper withdrawn by ADR 0026 |
| CONT-001 | Every container operation MUST use the fixed rootless runner; caller flags/environment MUST NOT widen access | test_CONT001_* |
| CONT-002 | Every build MUST prove scope limits and run the uncached two-step probe, without fallback | test_CONT002_*; live acceptance pending |
| CONT-003 | Runs MUST prove limits and exactly two host mounts before starting image code | test_CONT003_*; live acceptance pending |
| CONT-004 | Every attempted recipe MUST append one audit record and archive its exact inputs | test_CONT004_* |
| CONT-005 | Cleanup MUST refuse links and mounted workspaces and retain failures | test_CONT005_*; cleanup failure tests |
| CONT-006 | Worktrees MUST share a budget; cancellation MUST drain started work before unlock | test_CONT006_*; live acceptance pending |

Previous SUP-001 wording remains above as historical scope; its direct wrapper
mechanism is superseded by ADR 0026. The dependency-lock rework is pending.

Standard: tool-neutral outcome. Pattern: optional approach with costs. Choice:
owner decision in an ADR. Profile: kind of output. Stack: optional technology
module. Maturity: enforced readiness level. Data recipient: provider or endpoint
that sees content, independent of the CLI tool name.
