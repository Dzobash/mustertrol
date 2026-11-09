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

## Bootstrap

1. Install Git and rootless Podman (or Docker) through your operating system's
   package manager. For the generated repository, install GNU Make and
   [mise](https://mise.jdx.dev/getting-started.html), then run `mise install`
   against its reviewed tool pins. Do not install Python packages on the host.
2. Obtain a local mustertrol clone from the owner. Read the licence status and
   [kickoff guide](KICKOFF.md).
3. Build the locked Copier image locally with `./mustertrol image-build`.
   The wrapper records the image's immutable local ID outside the repository;
   it never pulls a mutable runtime tag.
4. After a template release exists, generate from a local clone:

   ```sh
   ./mustertrol new ../my-project --vcs-ref v0.1.0
   ```

   This wraps `copier copy --vcs-ref v0.1.0 <template-path> <target>`.
   General Copier syntax is `copier copy <template-url-or-path> <target>`;
   pin a reviewed tag with `--vcs-ref`. Prefer a local clone so the container
   needs no network. `v0.1.0` is an example, not an existing release.
5. Questions select the product profile, optional stacks, forge and independent
   visibility, maturity, AI tools **and receiving providers/endpoints**, pipeline
   location and visual identity timing. Never put secrets or personal data in
   answers. [Question reference](docs/reference/questions.md).
6. In the new directory, run `make check`. It must initially fail if your
   external privacy pattern file is absent. Run `make privacy-init`, populate
   that file yourself, rerun `make check`, and follow the
   [first-hour checklist](docs/how-to/first-hour.md).

For later updates, start from a clean committed branch and run
`/path/to/mustertrol/mustertrol update --vcs-ref <reviewed-tag>` from the generated
repository. This wraps `copier update`. Review conflicts and all changes, run
`make check`, obtain an exact-commit local review, then publish only when
authorized. See [updates and file ownership](docs/how-to/template-updates.md).

[Documentation](docs/README.md) · [Contributing](CONTRIBUTING.md) ·
[Security](SECURITY.md) · [Decisions](docs/adr/README.md)

## Origins

mustertrol generalises practices developed in apptrol. apptrol link: **owner to
supply**.
