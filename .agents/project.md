# Project Rules: Details

Part of the rules in [`AGENTS.md`](../AGENTS.md), [Section 9](../AGENTS.md#9-project-specific-rules--active-gates), and as binding as that section. Read it before you plan, change, or review anything in this repository. Only this repository uses this file, so change it here.

## General

- **Shared rules and skills:** Sections 1–8 of `AGENTS.md`, every other file in `.agents/`, and the quota check in the settings of the agent tools are maintained in the owner's private `agentrol` repository. Change them there first, then copy them here with its copy command ([ADR 0062](../docs/adr/0062-shared-agent-rules-from-agentrol.md)).
- **Skill copies:** `.claude/skills/` holds exact copies of the skill folders in `.agents/skills/`, because this project's checks refuse links. Never edit the copies.
- **This project's own skills:** `None.`
- **Explanations:** The owner wants to learn while working. Explain every choice you ask them to make in plain language, with a short example.
- **Repository creation & kickoff:** Legacy Copier files and entry points are **withdrawn**. Repository creation follows [`KICKOFF.md`](../KICKOFF.md) (which requires no container engine). Always run the kickoff interview (`KICKOFF.md`) before generating a repository.
- **License:** MIT ([ADR 0015](../docs/adr/0015-licence.md)).
- **Verification & test commands (allowed in [Section 1](../AGENTS.md#1-boundaries)):**
  - Gate: `make check`
  - Container runner: `make container-run RECIPE=<name> AGENT=<model>` (**blocked without per-command approval while the [container gate](#container-gate) is open**)
- **Live-setup / hardware targets:** `None.`
- **Off-limits reference paths:** `design/` is owner-supplied reference material excluded from this implementation's distributable tree. **Never read `design/` unless the owner names the exact file in chat, and never modify or stage anything inside `design/`.**

## Active temporary gates

Delete each part, also in `AGENTS.md`, once the owner has closed it in writing.

### Container gate

**Container boundary — Round 2c ([ADR 0026](../docs/adr/0026-audited-containers.md); owner decision 2026-11-09):** Every container pull, build, and run belongs to the single audited runner in `ADR 0026`. **Explicit owner approval is required for each pull, each build, and each run** (name the exact image and purpose in every approval request) until **F1 and F2** are fixed, that commit has a clean local review, and the owner closes this gate in writing. Tests using fake engines do **not** close this approval gate. Once closed, use only `make container-run RECIPE=<name> AGENT=<model>`.

- This gate covers pulls and builds as well as runs, also where Sections 1–8 only say "gated container runs". Only the coordinator asks for these approvals.
- [Containers](../docs/how-to/containers.md#frozen-status-and-rules) explains the runner and names one more finding, G1, that must be fixed before the gate can close.

### Current checkpoint boundaries

Tool command adapters and CI audit upload are not yet implemented at this checkpoint — report checks that depend on them as `NOT RUN`, never as passed.

## Review-finding triage

This rule adds to "Findings" in [Section 7](../AGENTS.md#7-review). Where they differ, this rule applies here.

Review-finding triage rule:

- A review finding blocks only if it was introduced by the current issue or
  lies inside its scope, or it is high severity or a silent pass.
- Every other finding becomes an issue.
- Security findings go through private reporting ([SECURITY.md](../SECURITY.md)),
  never a public issue.

## Scanner scope guard

Guarded paths have two tiers. Both tiers are exact repository-relative path
lists kept canonically in `tools/scope_guard.py`, mirrored here and in
`tools/merge_pr.py`, and enforced by `tests/test_scope_guard.py`.
`tools/check.py` (and its template and example copies) is explicitly not
frozen.

### Frozen scanner paths

Changes are allowed only for a correctness or security defect that blocks a
roadmap issue or a kickoff, a high-severity finding, or a silent whole-tier
pass. A pull request that changes any path below needs either
`Scope-Exception: #<n>` naming an open issue carrying `bug` and not `backlog`
with owner `Scope-Approved:` comments covering every changed guarded path, or
`Scope-Exception: private-report` confirmed by an owner
`Scope-Approved: private-report <head_sha>` comment on the pull request.

- `examples/integer-total/tools/history_messages.py`
- `examples/integer-total/tools/history_scan.py`
- `examples/integer-total/tools/metadata_documents.py`
- `examples/integer-total/tools/metadata_images.py`
- `examples/integer-total/tools/privacy-patterns.txt`
- `examples/integer-total/tools/privacy.py`
- `examples/integer-total/tools/privacy_init.py`
- `examples/integer-total/tools/privacy_rules.py`
- `examples/integer-total/tools/scanner-pin.json`
- `examples/integer-total/tools/scanner.py`
- `examples/integer-total/tools/strip_metadata.py`
- `template/files/tools/history_messages.py`
- `template/files/tools/history_scan.py`
- `template/files/tools/metadata_documents.py`
- `template/files/tools/metadata_images.py`
- `template/files/tools/privacy-patterns.txt`
- `template/files/tools/privacy.py`
- `template/files/tools/privacy_init.py`
- `template/files/tools/privacy_rules.py`
- `template/files/tools/scanner-pin.json`
- `template/files/tools/scanner.py`
- `template/files/tools/strip_metadata.py`
- `tools/history_messages.py`
- `tools/history_scan.py`
- `tools/metadata_documents.py`
- `tools/metadata_images.py`
- `tools/privacy-patterns.txt`
- `tools/privacy.py`
- `tools/privacy_init.py`
- `tools/privacy_rules.py`
- `tools/scanner-pin.json`
- `tools/scanner.py`
- `tools/strip_metadata.py`

### Control-plane paths

Changes are allowed for defects and for other work tracked in an open issue
without the `backlog` label, always with the owner's approval
(`Scope-Exception: #<n>` naming such an issue, with any other labels or none,
and owner `Scope-Approved:` comments covering every changed guarded path, or
`Scope-Exception: private-report` confirmed by an owner
`Scope-Approved: private-report <head_sha>` comment on the pull request).

- `.github/workflows/scope-guard.yml`
- `Makefile`
- `tools/merge_pr.py`
- `tools/scope_guard.py`

Owner approval on an issue is a comment by the repository owner (checked by
author identity) with a line `Scope-Approved: <path>, <path>` listing exact
repository-relative paths with no globs. The approved set is the union of the
owner's current comments on that issue, read live through the API; paths in
the issue body or in other users' comments do not count, and agents never post
owner approvals. `make merge` from a clean checkout whose `HEAD` equals the
freshly fetched `main` tip is the only permitted merge route for a pull
request that changes a guarded path.
