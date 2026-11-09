# Bootstrap a repository

This guide works with or without an AI tool. Generation remains unavailable
until the Copier milestone ships; commands describe the intended interface.
No tag or public template URL exists yet. Obtain the clone from its owner.

## Install prerequisites

On Debian or Ubuntu, the operating system packages are a starting point:

```sh
sudo apt-get update
sudo apt-get install git podman make
```

Use the equivalent signed packages on another operating system. Prefer
rootless Podman; Docker needs a running engine and access to its socket.
Neither grants permission to touch production or the owner's homelab.

Install mise using the [official installation guide](https://mise.jdx.dev/getting-started.html).
Review its installer or package before running it. After generation, `mise
install` installs the versions in `mise.toml`; `mise exec -- make check` uses
them. Python package installs on the host are not the primary bootstrap.

## Decide before generating

Discover the purpose, users, outputs, constraints, budget, operations skills,
related repos and definition of done. Compare 2–3 approaches, including ongoing
cost and exit cost. The owner decides and records ADRs. An AI follows this
same process; it cannot select an example on the owner's behalf.

Read the [question reference](../reference/questions.md). Record approved
answers without secrets. Open choices remain Proposed ADRs. With AI, explicitly
name the provider or endpoint allowed to receive the content; naming a CLI
tool does not answer that question.

## Build and generate

Use a local clone (replace the placeholder paths with your own):

```sh
cd /path/to/mustertrol
./mustertrol image-build
./mustertrol new ../my-project --vcs-ref v0.1.0
```

The wrapper builds from `Containerfile`, verifies all Python package hashes,
records the local immutable image ID in the user cache, and runs without
network. Only the target and read-only local template are mounted. No host
home, credentials, Docker socket or external pattern file is mounted.

Equivalent native Copier commands, **only if native installation was separately
approved**, are:

```sh
copier copy --vcs-ref v0.1.0 /path/to/mustertrol ../my-project
copier copy --vcs-ref v0.1.0 <template-url-or-path> <target>
```

The angle-bracket command is syntax, not a literal shell command. Native Copier
can be installed in an isolated environment with `uv tool install copier` or
`pipx install copier`; both fetch transitive Python packages on the host and
are alternatives, not the recommended path. Install uv or pipx only through
reviewed operating-system packages if you choose this route.

For a remote source, clone and inspect it with Git first, including its tag
and provenance. Then pass the local clone to the wrapper. Fetching and runtime
generation are separate operations; the wrapper never enables runtime network.
Do not use `--trust`: this template should need no executable Copier tasks.

## After generation

```sh
cd ../my-project
git init -b main
make check
make privacy-init
# Populate the external pattern file yourself; agents must not read it.
make check
```

The first gate fails until the external file exists. Empty initialization warns
every run and catches no identifiers. Read [privacy](../reference/privacy.md).
CI must create or mount its own file outside the checkout; do not commit it.

Install the reviewed tool versions with mise and configure pre-commit hooks
using the generated repository's instructions. Follow the
[first-hour checklist](first-hour.md). Commit a green foundation, request an
independent exact-commit review locally, and publish only when authorized.

## Update later

See [template updates](template-updates.md). Keep the local clone available at
its recorded path; container answers must record a reproducible source path.
Until the update round-trip test ships, moving that source is unsupported.

Sources: [Copier generation](https://copier.readthedocs.io/en/stable/creating/),
[configuration](https://copier.readthedocs.io/en/stable/configuring/),
[updating](https://copier.readthedocs.io/en/stable/updating/).
