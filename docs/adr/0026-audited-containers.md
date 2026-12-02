# 0026: Route all containers through a proven, audited rootless runner

Status: Accepted (owner's SPEC standard 29; implementation not live-validated)
Supersedes: 0018
Superseded-by: 0028

Supersedes: ADR 0018's direct engine wrapper and external writable target mount.
The Debian-package and signed Betterleaks rework remains pending ADR 0025.

## Context

The owner adopted apptrol ADRs 0034 and 0037 in full. The earlier wrapper
accepted Docker, built without the aggregate scope budget and recorded no
audit ledger. Its runnable interface must be withdrawn while the replacement
is built. Earlier ADRs and commits are retained as history.

## Decision

One public entry, `make container-run RECIPE=self-test AGENT=gpt-6.1-sol`,
calls `tools/container-run`. It clears the environment before isolated Python
starts. Recipe and audit label are validated data. Other arguments and session
variables are ignored. No arbitrary command, image, mount or engine option is
accepted. Typed Docker, Podman and Buildah and wrappers bypassing this runner
are forbidden by policy; argument-aware tool adapters remain later work.

```text
shared Git-common-dir budget lock (held through drain and audit)
  -> rootless proof -> archived recipe
  -> limited delegated user scope (512 MiB, zero swap, 256 tasks)
     -> uncached pinned two-RUN build probe -> recipe build
  -> create -> inspect two host mounts -> OCI init (waiting)
  -> host kernel proof -> start -> cleanup -> one audit line
```

The scope's kernel files must prove all three limits before engine builds.
The worker moves to a supervisor leaf and delegates memory and pids to a build
leaf. A digest-pinned Debian probe checks the exact ancestor in two separate
uncached RUN steps. Only that trusted probe sees the host cgroup namespace;
the recipe build uses a private namespace. Builds have one job and nice 10,
empty registry authentication and certificate directories, no proxy, and no
host Git transports, prompts or global configuration. The probe image is
removed after success. Builds may fetch the pinned base; no image is pushed.

Runs accept only an immutable image ID. They use `--pull=never`, network none,
512 MiB, no swap, 256 tasks, nice 10, dropped capabilities, no-new-privileges,
a read-only root filesystem and cgroup mount, no inherited environment or
image volumes, and exactly two host bind mounts: checkout to `/src` read-only,
`.tmp/run-<id>` to `/work` writable. HOME is `/work/home`; the recipe creates it.
The process is root inside the rootless namespace, never host root. Before
start, host-read `/proc` and cgroup-v2 files prove memory, swap, tasks, nice,
only loopback networking and the read-only cgroup mount. Image checks cannot
substitute for that proof. Missing support fails with no fallback or host fix.

One slot is deliberately conservative and within apptrol's eight-slot ceiling.
Git worktrees share the common-dir lock. Available memory must leave 4 GiB free
in addition to the run budget. Separate clones and unrelated workloads are
outside that lock. Cancellation signals to the runner or its process group
wait for its separated worker group, then return 130/143. There is no finite
drain deadline; SIGKILL, machine loss or signals to every descendant cannot
guarantee cleanup or audit completion.

`.audit/recipes/<hash>/` archives recipe and enforcement inputs, with no host
paths. The hash covers both. These files and `.audit/runs.log` are committed;
`.audit/logs/` and `.tmp/` stay local. One durable ledger line records UTC,
run id, declared agent, branch, full source SHA, dirty flag, recipe, hash,
immutable image if available, slots, PASS/FAIL and duration. Only the generated
ledger is excluded from dirty detection. Live acceptance requires committed
source and snapshots, `dirty=no`, and review; mocks are never evidence of that.
Successful workspaces and logs are removed. Failures are retained. Cleanup
refuses symlinks, hard-linked ledgers and mounts at or below a workspace;
subordinate-owned output is removed through Podman's user namespace.

## Logging and limits

Events: preflight refusal (no container attempted), failed scope/probe/proof,
recipe completion, cleanup failure, cancellation drain. Attempted recipe runs
write PASS/FAIL even when a prerequisite fails; a cleanup failure changes PASS
to FAIL. Full diagnostics remain local and are not printed into agent context.
CI artifact upload, bulk retained-run cleanup and generated adapters are not
implemented here. Until live acceptance, owner approval is still required for
each pull, each build and each run. A checked-in script alone is not permission.

## Rejected options and consequences

Docker/rootful engines, unlimited fallback, image-reported proof, writable
external targets and manual direct-engine commands conflict with the decision.
The old Copier commands now fail closed. Future `new` and `update` must work in
the per-run folder and publish reviewed output separately, with a tested update
round trip. No host install, delegation, remote or forge change is authorized.

The sole new image pin is the Debian self-test/probe base. See
[maintenance evidence](../reference/round-2c-maintenance.md) for current flags;
it is a bootstrap candidate, not an approved general-purpose tool image.

## Validation note — 2026-11-09

The owner approved exactly one bootstrap invocation on committed source
`404cc626f164d78970acb9da304750d884ec69e7`: fetch the pinned Debian base if
absent, build the temporary two-step probe, build the self-test image and run
it once. No retries, host setting changes or general toolchain waiver were
approved. The known source-package flags in the maintenance record were part
of that request; this is not approval of the Copier candidate in ADR 0025.

The invocation passed. Ledger record `run-b93fed5b` identifies `dirty=no`,
recipe hash `69651b28c8e1ccb41ba8b226cca0ead10701a2d5b03c919a25275a58019777fc`,
image `sha256:de2937be5799ee6e008c8471963ae5bafef3263d2725efe60f0dc0776babab7a`
and PASS. The runtime transaction took 2 seconds. This proves the two build
steps, host-read runtime proof, recipe exit status and successful cleanup on
this host for this exact revision. The retained ledger and archived inputs
are the evidence; no additional invocation was made.

The temporary probe image was removed. The self-test image was built under
`localhost/mustertrol:<recipe-hash>`. The pinned base was available to both
builds; the ledger does not distinguish an actual base fetch from a cache hit
or retain the temporary probe's image ID. That provenance limitation must not
be described as a verified new pull. The successful workspace and local log
were confirmed absent; the archived recipe still matches the source hash.

Independent peer review, command-policy adapters, CI artifact upload, bulk
failed-run cleanup and application toolchain adoption remain pending. This
single recipe does not establish support for other images, architectures,
Forgejo workflows or generated repository checks.

## Approval-gate clarification — 2026-11-09

The original status line's “implementation not live-validated” predates the
successful single invocation recorded above. Peer review of `34d7c32` has now
identified F1–F9; the earlier statement that review is pending is historical.
The round-2d changes require new live evidence and an exact-commit peer review.
The current approval-gate decision is stated only in
[AGENTS.md, Container boundary](../../AGENTS.md#container-boundary-round-2c);
that decision supersedes this ADR's earlier acceptance/approval wording.
The prior PASS covers its recorded revision only. It grants no approval for a
round-2d invocation, retry or general toolchain use.

## Round-2d single validation — 2026-11-09

After F1–F8 were committed and the tree was clean, the owner approved exactly
one `make container-run RECIPE=self-test AGENT=gpt-6.1-sol` invocation on
`779152285e224f7e391436cc75417d46ab4a89c7`. Approval named the existing pinned
Debian base, temporary probe and self-test image; it covered a base fetch if
absent, both builds and one run, with no retry. No other invocation was made.

Ledger `run-9c7e6d6f` records `dirty=no`, PASS and 2 seconds, recipe hash
`e12723b603133c631d2477f11defc3d150c1f3cb30ceec08401f6466384122c4`, image
`sha256:a86b306f9d1462874f0db2e72718f6246fa766d343ec9b1a65762c0454b8d19a`.
The archived bytes match the source's recipe and enforcement inputs. The
successful workspace and local log were confirmed absent. This revision's
PASS also requires removal of the built recipe image; no separate image-store
inspection was performed. The ledger does not distinguish a base fetch from
reuse of the pinned base and does not record the temporary probe image ID.

This evidence covers this one recipe and source revision on this host.
Independent exact-commit peer review of the fixes is still pending. The
[approval gate](../../AGENTS.md#container-boundary-round-2c) is unchanged;
this invocation does not close it or authorize another operation.

## Status note — 2026-12-02

Under [ADR 0054](0054-freeze-container-runner-and-keep-audit-records.md)
(owner full-auto choice, option b), the development container runner is frozen
pending a revisit at release `0.1.0`, when it will be retired if no container
need has appeared. The operational runner rules and the still-open
per-operation approval gate now live in
[docs/how-to/containers.md](../how-to/containers.md) rather than in
`AGENTS.md`. A privacy review of the tracked `.audit/` files found no personal
data, host paths or infrastructure details, so `.audit/` stays tracked as
historical evidence and no Git history is rewritten.
