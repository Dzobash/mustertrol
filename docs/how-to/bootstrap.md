# Bootstrap a repository

Generation is not shipped. Use this guide with or without an AI tool; there
is no release tag or public template URL yet. Obtain the clone from its owner.

## Existing prerequisites

The container runner needs Git, GNU Make, Python 3, rootless Podman and a
systemd user manager with delegated cgroup-v2 memory and pids controllers.
The owner provides these prerequisites. Agents install nothing on the host
and change no host settings. Missing support stops the check without fallback.
`mise.toml` records pins only; do not run `mise install` to fetch host tools.

Follow [audited container bootstrap](containers.md) for the approval gate,
self-test, audit record and retained diagnostics. The older direct-engine
Copier wrapper is disabled. Toolchain adoption, hooks and template generation
are later milestones; this guide does not certify them.

## Decide before generating

Discover purpose, users, outputs, constraints, budget, operations skills,
related repositories and done when. Compare 2–3 approaches with ongoing and
exit cost. The owner decides and records ADRs; examples are never defaults.
Read the [question reference](../reference/questions.md). Keep secrets out of
answers; unresolved choices remain Proposed ADRs. Name allowed receiving
providers/endpoints separately from the selected AI tools.

## Intended generation and update contract

Copier's syntax is `copier copy --vcs-ref <reviewed-tag> <template> <target>`.
This is a design contract, not an enabled host command. Generation must run
inside the audited recipe's writable per-run folder, with the checkout read-
only and no network. A future output step must preserve those restrictions.
No executable Copier tasks or `--trust` are allowed. A tested offline
`copier update` round trip must settle the recorded source path first.

After generation ships, use a named task branch and run `make check`. It fails
if the external tier-2 pattern file is missing. The owner initializes/populates
it; an empty file warns on every run and catches no identifiers. Agents never
read or recreate the real list. See [privacy](../reference/privacy.md).
CI supplies its own file outside the checkout. Plain git hooks through
`core.hooksPath`, calling the same gate, will be installed by `make setup`;
that implementation is still pending. No pre-commit framework is used.

Follow the [first-hour checklist](first-hour.md), obtain exact-commit local
review, and publish only with authorization. See
[update ownership and conflicts](template-updates.md) before template upgrades.
