# 0054: Freeze the development container runner and keep public audit records

Status: Accepted (owner, 2026-12-02, full-auto: option b)
Amends: 0026

Amends: [ADR 0026](0026-audited-containers.md) (runner lifecycle status,
approval-gate home and public audit-record review).

## Context

Mustertrol's development container runner ([ADR 0026](0026-audited-containers.md))
is not part of the consumer template ([ADR 0028](0028-ai-creation-route.md)) and
is not required for repository creation. Its per-operation owner approval gate
has remained open since 2026-11-09: round-2d committed F1–F8 and validated
`self-test` once at `7791522`, and the round-2d peer review of `4699606` left
G1 (`COPY --from=`, `RUN --mount=…from=` and heredoc parser acceptance) unfixed
(see [known issues](../reference/known-issues.md)). Despite having no active
workload, the runner's `round 2c` section was the longest section in root
`AGENTS.md`.

In addition, `.audit/runs.log` and `.audit/recipes/` are tracked in the public
repository per ADR 0026. Before deciding whether to keep them tracked, a
privacy review of every tracked file under `.audit/` was required.

### Privacy review of tracked `.audit/` contents (2026-12-02)

All 17 tracked files under `.audit/` were inspected directly (all are already
public on `main`):

- `.audit/runs.log` (2 lines): records UTC timestamps, random run IDs, a
  declared AI model label, a development branch name, public Git commit SHAs,
  `dirty=no`, recipe name (`self-test`), recipe SHA-256 hashes, local built
  image SHA-256 digests, job count (`1`), `result=PASS`, and duration in
  seconds.
- `.audit/recipes/<hash>/` (2 archives, 16 files total): archived copies of
  the public `self-test` recipe (`Containerfile` pinned to a public Debian base
  digest and `commands.sh` checking `/src`, `/work` and `/work/home`) and
  archived copies of the public runner enforcement inputs under `_runner/`
  (`containers/containers.conf`, `containers/empty-hooks/.keep`,
  `containers/probe.Containerfile`, `containers/probe.sh`,
  `tools/container-run`, `tools/container_runner.py`).
- `.audit/logs/` is ignored in `.gitignore` and is not tracked.

Review result: no personal data, no host paths, no credentials or tokens, and no
private infrastructure details appear in any tracked `.audit/` file.

## Decision

Under full-auto mode, the owner selects **option (b)** from GitHub issue #8:

1. **Freeze the development container runner now.** Keep `tools/container-run`,
   `tools/container_runner.py`, `containers/`, `tests/test_containers.py` and
   `make container-run` in place with no further feature work and with G1
   unfixed. The per-operation owner approval gate stays open; tests with fake
   engines do not close it.
2. **Move the operational container rules out of root `AGENTS.md`.** Root
   `AGENTS.md` drops its round-named section and keeps at most a three-line
   container rule pointing to [docs/how-to/containers.md](../how-to/containers.md),
   which becomes the home of the runner rules and open approval gate.
3. **Revisit at `0.1.0`.** If no concrete container need appears by release
   `0.1.0`, retire the runner under **option (a)** (removing the active runner
   files while preserving Git history).
4. **Keep `.audit/` tracked and rewrite no history.** Because the privacy
   review found no private data in the already-public tracked files,
   `.audit/runs.log` and `.audit/recipes/` remain tracked as historical audit
   evidence for the two recorded runs, and `.audit/logs/` remains ignored. If a
   later decision stops tracking `.audit/`, the `.gitignore` rule and the gate
   must change together, and no Git history may be rewritten without explicit
   owner approval.

## Rejected options

- **Option (a): retire the runner immediately, keeping history.**
  - Cost: low now (one removal PR), zero ongoing maintenance.
  - Exit cost: moderate if a container workload appears before `0.1.0` (must
    restore from Git history and re-review). Deferred as the `0.1.0` revisit
    trigger instead of acting early.
- **Option (c): fix F1, F2 and G1 (F1–F8 were committed in round 2d, leaving
  G1 open), re-validate live and run peer review.**
  - Cost: code changes, parser hardening, owner-approved live Podman run and
    independent exact-commit review for a development-only tool with no current
    workload.
  - Exit cost: low, but unnecessary work before a real container need exists.
- **Stop tracking `.audit/` now (or rewrite history).**
  - Cost: extra `.gitignore` and gate changes, plus coordination cost if
    history were rewritten.
  - Exit cost: low for untracking, high/destructive for history rewrite.
    Unnecessary because the tracked files are already public and contain no
    private data.

## Consequences

- Root `AGENTS.md` becomes shorter and free of round-named sections while
  retaining the branch, commit-trailer and privacy-check rules in their own
  section.
- The open approval gate and all runner constraints remain binding via
  [docs/how-to/containers.md](../how-to/containers.md); no container operation
  is authorized by this ADR.
- No runner code, recipe, `.audit/` file, `.gitignore` entry or Git history is
  modified.
- Revisit trigger: before tagging release `0.1.0`, confirm whether any
  container need has emerged; if not, open a follow-up change to retire the
  runner under option (a).
