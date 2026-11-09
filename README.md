# mustertrol

An AI-guided Copier template for one repository at a time: software,
infrastructure or documentation. Standards say what must be true; patterns offer
options; the owner records choices as ADRs.

**Round 2 is under construction.** The foundation and interview materials are
usable. Repository generation is not yet shipped. There is no release tag,
published image, remote URL or granted redistribution licence yet.

With an AI tool, say: **"use mustertrol to start a new repository"**. The tool
must interview you and get decisions before generating anything. Without AI,
follow the same [bootstrap how-to](docs/how-to/bootstrap.md).

## Round 2c bootstrap checkpoint

Container execution now goes through one audited rootless Podman candidate.
The self-test passed once on committed source `404cc62`; independent peer
review and toolchain adoption remain pending. Every operation uses the runner;
bootstrap approvals are required until it works. Earlier Copier commands fail
closed. See the
[container bootstrap guide](docs/how-to/containers.md). Generation is not ready.

## Bootstrap

1. Obtain a local clone from the owner; read the licence status and
   [kickoff guide](KICKOFF.md). Decide the product profile, optional stacks,
   forge, visibility, AI receiving providers/endpoints and definition of done.
2. The audited runner needs existing Git, GNU Make, Python 3, rootless Podman,
   and a delegated systemd user manager with cgroup v2. Agents do not install
   host tools or change host settings. `mise.toml` is a pin file only.
3. Follow the [container bootstrap guide](docs/how-to/containers.md).
   Its self-test is the only enabled recipe; separate owner approval remains
   required for each pull, build and run until live validation succeeds.
4. Copier generation and updates remain unavailable. The intended Copier
   interface is `copier copy --vcs-ref <reviewed-tag> <local-template> <target>`
   inside an audited recipe, with no executable template tasks or host Python
   installs. The per-run output and offline update round trip still need tests.
5. Once generation ships, the new repository runs `make check`; a missing
   external tier-2 file fails closed. The owner uses `make privacy-init` and
   populates the file. Agents never read it. Hooks will be plain git hooks
   installed by `make setup`; that setup milestone is pending.

See the [bootstrap how-to](docs/how-to/bootstrap.md),
[questions](docs/reference/questions.md), [first-hour checklist](docs/how-to/first-hour.md)
and [planned update ownership](docs/how-to/template-updates.md).

[Documentation](docs/README.md) · [Contributing](CONTRIBUTING.md) ·
[Security](SECURITY.md) · [Decisions](docs/adr/README.md)

## Origins

mustertrol generalises practices developed in apptrol. apptrol link: **owner to
supply**.
