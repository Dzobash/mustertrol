# Audited container bootstrap

## Frozen status and rules

Under [ADR 0054](../adr/0054-freeze-container-runner-and-keep-audit-records.md)
(owner full-auto choice, 2026-12-02), the development container runner is
**frozen** pending a revisit at release `0.1.0`, when it will be retired if no
container need has appeared. The runner is a mustertrol development tool only;
it is not part of the consumer template ([ADR 0028](../adr/0028-ai-creation-route.md)).

Rules and open approval gate (moved from `AGENTS.md` per ADR 0054):

- Rootless Podman only. Every pull, build and run belongs to the one audited
  runner in [ADR 0026](../adr/0026-audited-containers.md).
- **Approval gate (open):** explicit owner approval for each pull, each build
  and each run stays required while the runner is frozen and
  [G1](../reference/known-issues.md#g1-unpinned-images-outside-from-medium-deferred)
  is unresolved (F1 and F2 were committed with F1–F8 in round 2d, leaving G1
  open). Name the image and purpose in each approval request. Closing the gate
  requires fixing G1 alongside the earlier F1 and F2 fixes, a clean review of
  the exact commit and the owner's confirmation in writing.
- After approval (or if the gate is ever closed), use only
  `make container-run RECIPE=<name> AGENT=<model>`.
- Typed `docker`/`podman`/`buildah`, rootful engines, wrapper bypasses and host
  installs are forbidden. A missing capability fails; never weaken a limit or
  change host settings.
- Tests with fake engines do not close this approval gate.
- Tool command adapters, bulk retained-run cleanup and CI audit upload are not
  implemented at this checkpoint.
- The legacy Copier files and entry points are withdrawn by ADR 0028.
  Repository creation follows [KICKOFF.md](../../KICKOFF.md) and needs no engine.

## Validation history and invocation

The self-test passed on committed sources `404cc62` and `7791522`, each with
`dirty=no` and one owner-approved invocation; see ADR 0026's dated validation
notes and `.audit/runs.log`. Peer review of `34d7c32` reported findings;
F1–F8 were committed before the second run, and the round-2d review of
`4699606` found G1 still open; see
[the deferred finding](../reference/known-issues.md). The one-shot bootstrap
approvals granted no retries and no waiver for the later toolchain findings.

After approval, the first validation command is:

```sh
make container-run RECIPE=self-test AGENT=gpt-6.1-sol
```

This attempts one uncached two-step probe build and one self-test image build,
using the exact Debian digest in the recipe, then one self-test container run.
The engine may fetch that pinned base if absent. Every `FROM` in the probe and
recipe must name an image with `@sha256:<64 hex>` or a previously declared stage.
The runner checks this before any engine operation. Variables, unpinned tags,
parser directives and `FROM` options are refused; use plain `FROM image [AS stage]`.
This pin check does not replace the dependency maintenance review. Both builds run under the
fixed user-scope budget. There are no package installs in this recipe. Missing
delegation or any failed proof stops execution; report it instead of retrying
with weaker flags. For another attempt, follow the approval gate above.

## Audit records, signals and limits

Review the one-line `.audit/runs.log` record. A PASS requires host proof, exit
zero and successful cleanup. The recipe image built for the run is removed
by its immutable ID after the container is removed, on success or failure;
failed image removal turns PASS into FAIL. Every invocation rebuilds uncached. Only `dirty=no` on committed source counts as
acceptance evidence. Exact recipe/enforcement snapshots are committed beside
the ledger; full logs and failed workspaces stay ignored and local. Under
ADR 0054, a 2026-12-02 privacy review of the tracked `.audit/` files found no
personal data, host paths or infrastructure details, so they remain tracked and
no Git history is rewritten. If `.audit/` later stops being tracked, the ignore
rule and the gate must change together, and no history may be rewritten without
owner approval. The script prints only status and relative retained paths; the
owner inspects full logs before sharing a redacted diagnostic. Do not paste raw
logs into AI context.

Send INT/TERM to the runner or its process group for graceful draining. It waits
for started work and records the actual result. Killing the entire process tree
does not have that guarantee. The shared budget lock stays held until completion.
A contending caller prints one waiting line before blocking for that slot.
There is no build, run or drain deadline; a hung operation can retain the slot
indefinitely (see ADR 0026).

Bulk retained-run cleanup is pending; never use broad recursive removal in its
place.

Requirements and events: [CONT-001 through CONT-006](../reference/requirements.md),
[ADR 0026](../adr/0026-audited-containers.md),
[ADR 0054](../adr/0054-freeze-container-runner-and-keep-audit-records.md).
