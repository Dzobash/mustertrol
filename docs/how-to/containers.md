# Audited container bootstrap

The self-test passed on committed sources `404cc62` and `7791522`, each with
`dirty=no` and one owner-approved invocation; see ADR 0026's dated validation
notes and `.audit/runs.log`. Peer review of `34d7c32` reported findings;
independent exact-commit review of the round-2d fixes is still pending.
Follow the [current approval gate](../../AGENTS.md#container-boundary-round-2c).
Every operation must use the runner; do not invoke engines directly or change
host settings. The one-shot bootstrap
approval granted no retries and no waiver for the later toolchain findings.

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
with weaker flags. For another attempt, follow the approval gate linked above.

Review the one-line `.audit/runs.log` record. A PASS requires host proof, exit
zero and successful cleanup. The recipe image built for the run is removed
by its immutable ID after the container is removed, on success or failure;
failed image removal turns PASS into FAIL. Every invocation rebuilds uncached. Only `dirty=no` on committed source counts as
acceptance evidence. Exact recipe/enforcement snapshots are committed beside
the ledger; full logs and failed workspaces stay ignored and local. The script
prints only status and relative retained paths; the owner inspects full logs
before sharing a redacted diagnostic. Do not paste raw logs into AI context.

Send INT/TERM to the runner or its process group for graceful draining. It waits
for started work and records the actual result. Killing the entire process tree
does not have that guarantee. The shared budget lock stays held until completion.
A contending caller prints one waiting line before blocking for that slot.
There is no build, run or drain deadline; a hung operation can retain the slot
indefinitely (see ADR 0026).

The earlier `./mustertrol image-build|new|update|version` interface is disabled
because it bypassed the audited script. `./mustertrol self-test` is an alias for
the same runner; choosing Docker is refused. Copier generation is not yet
shipped. Bulk cleanup of retained failed runs is pending; do not use a broad
recursive removal in its place. This candidate does not install hooks or claim
the complete quality gate passes.

Requirements and events: [CONT-001 through CONT-006](../reference/requirements.md),
[ADR 0026](../adr/0026-audited-containers.md).
