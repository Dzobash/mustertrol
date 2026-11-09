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
| SUP-001 | Primary generator MUST run from a hashed-lock, hardened container | Containerfile, wrapper checks; live validation recorded separately |

Standard: tool-neutral outcome. Pattern: optional approach with costs. Choice:
owner decision in an ADR. Profile: kind of output. Stack: optional technology
module. Maturity: enforced readiness level. Data recipient: provider or endpoint
that sees content, independent of the CLI tool name.
