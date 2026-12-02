# 0002: Demonstrate a Python standard-library command

Status: Proposed (maintenance approval; illustrative implementation only)

## Context

The example uses an existing Python interpreter; it introduces no package,
SDK, collector or host install. The round-2g owner brief chooses the CPython
`3.14` release line, accepting any 3.14.x patch for this example's check.
Actual program tests here use the available 3.14.4; the maintenance evidence
below records it as superseded, so passing tests do not approve installing
or shipping it or establish its security patch status.

## Decision

Demonstrate Python for a small portable CLI and its unittest/json tools.
The alternative is a compiled standard-library CLI: it adds a build step but
can avoid a runtime install. Both cost no service fees; translating this tiny
pure calculation has low exit cost. Language and dependency approval for a
real project still belongs to its user after a complete maintenance check.

## Maintenance evidence (read 2026-11-10)

- [Python downloads](https://www.python.org/downloads/) lists latest stable
  3.15.2 (2026-10-25), and maintained 3.14.10 (2026-10-25). The
  [3.14.4 page](https://www.python.org/downloads/release/python-3144/) says
  "has been superseded by Python 3.14.10"; 3.14.4 dates from 2026-04-07.
- [Version status](https://devguide.python.org/versions/) identifies supported
  maintenance branches. No archive or project deprecation was observed.
- [Security contact](https://www.python.org/dev/security/): PSRT, the security
  address at the Python domain; redistribution issues go to the distributor.
- The 3.14.10 release notes name CVE-2026-115557 (compromised CA distrust)
  and CVE-2026-114583 (`tarfile` filter link replacement). These are upstream
  fixes, not evidence about this machine's distributor backports. The host
  3.14.4 patch status is unverified; the release-line check is not security approval.
  The downloader never calls `extractall` or applies archive paths, and real
  network setup is NOT RUN in this task. No runtime-security waiver is made.
- [Sigstore guidance](https://www.python.org/downloads/metadata/sigstore/) says
  "Sigstore is the only method" for signing/verifying 3.14 artifacts. The
  release-manager table names the 3.14 maintainer; PSF and CPython core
  developers maintain the project. Verification here is NOT RUN.
- [Release page](https://www.python.org/downloads/release/python-31410/) and
  [advisories](https://github.com/python/cpython/security/advisories) are the
  maintenance starting points. Complete open OSV/CVE inventory, distributor
  patch analysis and release signature verification are **NOT RUN** here.
  The template's ADR 0025 records prior distro Python findings; no blanket
  waiver or new approval is made. Release metadata supports integrity checks,
  but nothing is downloaded or verified in this example.

## Rejected options

Installing a runtime or adding lint/logging dependencies silently would exceed
this task. An exact interpreter patch pin breaks on distribution patch updates;
exact pins and lockfiles remain necessary for dependencies.

## Consequences

The example's tailored gate accepts CPython 3.14.x and fails as NOT RUN on a
different release line or implementation. Program tests demonstrate behavior
only. A real kickoff must finish maintenance approval, obtain its chosen runtime
by an allowed route, and run the full gate; no host
install, production or publication permission follows from this example.
