# Round 2c container boundary maintenance evidence

Historical evidence only, not a current recommendation or adoption approval.
The generator route is withdrawn by ADR 0028; its old candidate evaluations
remain for provenance. No tool or image was rechecked or installed in round 2e.

Checked 2026-11-09. This step adds one image pin and no downloaded host tools.
Facts here are evaluation evidence, not vulnerability waivers. Owner discussion
of the base flags and live bootstrap approval remain required.

## Debian probe and self-test base

[Debian releases](https://www.debian.org/releases/) calls trixie the current
stable release, 13.7 dated 2026-09-12. No archive, deprecation, feature-complete
or successor notice was present for trixie. The project's five-year lifecycle
combines ordinary and LTS support. The
[official image metadata](https://raw.githubusercontent.com/docker-library/repo-info/master/repos/debian/remote/trixie-slim.md)
identifies OCI index `sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2`;
its amd64 image was built 2026-11-04. Other native architectures are in the
index; none has been executed by this round. The digest establishes integrity,
not independent authorship. No signature or attestation has been verified in
this round; signed Debian package metadata is not an OCI signature.

[Debian security](https://www.debian.org/security/) supplies advisories, tracker
links and the confidential reporting route through its security FAQ. Maintainer
roles visible in these sources are the Debian security team and Official Images
Debian maintainers; no new personal maintainer identity is inferred.

Known flags read from the vendor tracker:

- [dash](https://security-tracker.debian.org/tracker/source-package/dash):
  CVE-2026-102474 and CVE-2026-102473 are open, categorised as unimportant.
- [coreutils](https://security-tracker.debian.org/tracker/source-package/coreutils):
  CVE-2026-56392 and CVE-2026-56391 are open unimportant issues.
- [glibc](https://security-tracker.debian.org/tracker/source-package/glibc):
  multiple trixie entries say "vulnerable (no DSA)", including CVE-2026-97399,
  CVE-2026-95818 and CVE-2026-86805. This is not a clean-image claim.

These are source-package flags, not a fresh scan or a proof of the exact pinned
image's package versions or exploitability. The recipe is deliberately tiny:
shell/core utilities, fixed input, no application, secrets or external inventory.
The base is untrusted for runtime-limit proof, which comes from the host. That
is isolation context for the owner's decision, not an automatic exemption.
The earlier Copier candidate scan in ADR 0025 remains unresolved and is not
reused as a clean result for this base. Actual package inventory, SBOM and a
fresh scanner run remain NOT RUN pending the later supply-chain milestone.

## Installed platform prerequisites (not newly pinned or installed)

[Podman project](https://podman.io/) and
[release](https://github.com/podman-container-tools/podman/releases/tag/v6.1.4)
show stable 6.1.4 dated 2026-10-12. No archive/deprecation/successor notice was
seen. The release notes mention a gvproxy CVE fix and a signed tag whose key is
expired. The [advisory index](https://github.com/podman-container-tools/podman/security/advisories)
includes historical container-build escape and machine/kube-play issues;
the installed host dependency closure was not vulnerability-certified here.
The security policy page did not expose its full body to the fetcher; contact
verification is incomplete. No upstream Podman binary was downloaded or approved.

[systemd release](https://github.com/systemd/systemd/releases/tag/v262.2) shows
262.2 dated 2026-11-05, a signed tag and release automation. No archive,
deprecation or successor notice was seen. Its
[security policy](https://github.com/systemd/systemd/security/policy) identifies
the systemd-security reporting route and says reports must reproduce on main.
The [advisory page](https://github.com/systemd/systemd/security/advisories) was
read; this does not establish that the installed distro version has no CVEs.
No host version upgrade or setting change is proposed by this commit. Actual
kernel delegation and runtime enforcement must be proven by the runner.

Recheck the base and all tool/security sources on updates and on a forge-bot-
independent schedule. Do not promote this candidate to a tool image or suppress
findings without the owner's recorded decision and the required exact-SHA review.

## Bootstrap execution note — 2026-11-09

The owner approved one bounded validation using this base, with the flags
above disclosed. Both probe and self-test builds and the self-test run passed
on source `404cc62`, `dirty=no`, in ledger record `run-b93fed5b`. This was not
a fresh vulnerability scan, package inventory, signature verification or
approval of the earlier Copier/Betterleaks candidate. No additional third-
party tool was pinned or installed by this validation.
