# Requirements and glossary

RFC 2119 keywords express obligations. IDs are stable: withdraw, never reuse.
Trace changed IDs through commits, code/checks and manual records.

| ID | Requirement | Evidence |
| --- | --- | --- |
| CORE-001 | `make check` MUST be the same local, hook and CI gate | Makefile, consumer plain hooks and the [mustertrol Actions workflow](../../.github/workflows/check.yml). [Main passed on 2026-12-01](https://github.com/Dzobash/mustertrol/actions/runs/46752368724) with an empty personal-pattern file. |
| PRIV-001 | Missing external tier-2 file MUST fail; hit values MUST NOT print | privacy tests |
| PRIV-003 | Personal rules MUST use a separate scanner configuration without inherited filters; output MUST contain only rule ID, file and line | Rule, report and synthetic real-scanner checks |
| PRIV-004 | First branch pushes MUST run both history scans; scanners MUST NOT trust local Git configuration | History/hook tests and command regression |
| PRIV-005 | Only the user runs privacy-init; visible values MUST require terminal input/output; storage MUST stay external with owner-only permissions | Synthetic interview, conversion and path-refusal tests |
| PRIV-002 | Public tier-3 values outside designated files MUST block; private MUST warn | privacy tests |
| REV-001 | Every push MUST have an exact-commit independent local review | human record, not yet automated |
| GEN-001 | Unresolved choices MUST NOT become silent defaults | kickoff and ADR review |
| SUP-001 | Withdrawn by ADR 0028: container-based generator requirement | Historical ID retained; creation needs no generator or engine |
| CONT-001 | Every container operation MUST use the fixed rootless runner; caller flags/environment MUST NOT widen access | `test_CONT001_arguments_and_environment_are_fixed`, `test_CONT001_engine_prefix_is_complete`, front-door/Make data tests, root/rootless and checkout/branch refusal tests; policy adapters NOT RUN (not implemented) |
| CONT-002 | Every build MUST prove scope limits and run the uncached two-step probe, without fallback | `test_CONT002_each_kernel_limit_is_required`, `test_CONT002_build_worker_requires_scope_before_engine`, `test_CONT002_build_flags_probe_twice_and_use_private_recipe_namespace`; fake engine checks; single live run `run-9c7e6d6f` on source `7791522`, independent acceptance review pending |
| CONT-003 | Runs MUST prove limits and exactly two host mounts before starting image code | `test_CONT003_runtime_proof_rejects_each_mismatch`, `test_CONT003_mount_refusal_precedes_init_and_proof`, `test_CONT003_failed_host_proof_never_starts_and_audits_once`, success transaction checks init/proof/start order and complete scope argv; single live run `run-9c7e6d6f` on source `7791522`, independent acceptance review pending |
| CONT-004 | Every attempted recipe MUST append one audit record and archive its exact inputs | `test_CONT004_snapshot_rejects_tampering_and_hash_covers_enforcement`, transaction tests check one PASS/FAIL line, shared-lock test checks clean/dirty source metadata; crash/SIGKILL durability NOT RUN |
| CONT-005 | Cleanup MUST refuse links and mounted workspaces and retain failures | `test_CONT005_linked_ledger_and_nested_mount_refused`, `test_CONT005_mounted_workspace_retained_before_cleanup`, `test_CONT004_success_and_cleanup_failure_are_distinct`, `test_CONT003_nonzero_exit_status_retains_failure`; fake cleanup only |
| CONT-006 | Worktrees MUST share a budget; cancellation MUST drain started work before unlock | `test_CONT006_shared_lock_and_group_cancellation_drain_worker` (real lock/process-group signals, fake transaction), `test_CONT006_memory_reserve_refused_before_engine`; aggregate live budgets NOT RUN |

| GEN-002 | Fixed consumer files MUST be selected from the manifest and copied unchanged | Stdlib sample assembly and byte/mode checks |
| GEN-003 | Template version and complete confirmed answers MUST be recorded | project.json in each sample; kickoff guide |
| GEN-004 | Exactly seven starter standards MUST be active; others are available | Catalogue negative/drift tests |

Standard: tool-neutral outcome. Pattern: optional approach with costs. Choice:
owner decision in an ADR. Profile: kind of output. Stack: future optional technology
module, not shipped in v1. Maturity: enforced readiness level. Data recipient: provider or endpoint
that sees content, independent of the CLI tool name.
