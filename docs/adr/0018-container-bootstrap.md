# 0018: Run Copier in a hardened container

Status: Accepted
Superseded-by: 0026, 0028

## Context

Native Python installs pull unaudited transitive code onto the host. A tool manager does not reduce that trust surface.

## Decision

Build a Copier image from a digest-pinned base and a complete hashed dependency lock; install with --require-hashes and --no-deps. Run a recorded immutable image ID as non-root, network disabled, capabilities dropped, read-only root/template, only the target writable.

## Rejected options

Native install and mise-managed Python still install transitive packages on the host. A Go single binary generator loses Copier updates. No generator loses repeatability.

## Consequences

The lockfile is the audit surface, not proof of safety. Maintain base and dependencies via reviewed Renovate changes. CI must generate an SBOM and run vulnerability scans; unresolved results block release. A local build avoids trust in a pulled mustertrol image. Wrapper accepts only local templates: fetch with Git separately. uvx was temporarily used only in builder scratch before this owner update.


## Base and lock evidence (round 2)

Use **Python 3.14.10 slim-trixie**, pinned to the manifest digest in Containerfile.
Python lists 3.14 in bugfix support through 2030; 3.15 is also current but the
wheel-only dependency check found no PyYAML wheel for it. Do not add a compiler
or source-build dependency chain merely to move one minor version. Debian 13
trixie is stable; Debian 12 bookworm is oldstable and already past ordinary
support. Reject the full Python image: hundreds of unused packages enlarge the
attack surface and vulnerability noise. The full-image pull begun before the
owner correction completed, but that image is not used by this build.

Install only Git and CA certificates with --no-install-recommends from the
signed Debian and Debian-security snapshots dated **2026-11-08 00:00 UTC**;
remove apt lists. Disable snapshot Valid-Until freshness, never signature
verification. Record the resulting Debian package manifest in the image.
Base digest plus snapshot date fix the OS inputs; advancing either requires a
reviewed maintenance change. Current Python closure is Linux amd64 only.

The Python lock was resolved/downloaded in a disposable container, then every
wheel hashed with SHA-256. Build installs with --require-hashes, --no-deps and
--only-binary=:all:, followed by pip check. No dependency resolver or source
build runs during build. A lock hash establishes byte identity, not safety.
The base image's bundled pip is part of the digest-pinned base audit surface.
No generated image is published: the wrapper records an immutable local
sha256 image ID per recipe and engine. A release may later substitute a
reviewed registry manifest digest; no fabricated digest is present now.

Primary sources checked during round 2:

- [Python supported releases](https://www.python.org/downloads/).
- [Debian release/support table](https://www.debian.org/releases/).
- [Official Python image tags](https://hub.docker.com/_/python).
- [Debian snapshot archive](https://snapshot.debian.org/).

SBOM and vulnerability CI remain required before publication. The matrix and
image-scan workflow are not shipped in the foundation stage. No scan result is
claimed here. Hash-lock changes, base updates and snapshot advancement should
be proposed by Renovate and reviewed as one coherent image change.
