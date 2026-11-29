# Round 2b maintenance evidence

Historical evidence only, not a current recommendation or adoption approval.
The generator route is withdrawn by ADR 0028; its old candidate evaluations
remain for provenance. No tool or image was rechecked or installed in round 2e.

Checked 2026-11-09 against project pages, releases, policies and advisories.
These are candidate evaluations, not approved toolchain pins. No new runtime
version pin was adopted in the repository. The scratch recipe is experimental.
The previous foundation pins have not been certified under STD-32.

## Direct tools and base

| Candidate | Latest release and date checked | Notices, verification and security |
| --- | --- | --- |
| Debian trixie-slim | Debian 13.7, 2026-09-12 | "current stable"; supported through 2028-08-09, LTS to 2030-06-30. Digest-fixed OCI index; APT signed Release/Packages chain and fixed snapshot. Debian security team/contact from its security page. Open package findings, not clean. |
| Python (Debian 3.13) | Python 3.15.2, 2026-10-25; 3.13 is "security" through 2029-10 | Debian runtime 3.13.5-2+deb13u5; several open CVEs marked no DSA. PSRT contact via Python security page; distro reports go to Debian. Verified through signed distro metadata. No archive/deprecation/successor notice for supported 3.13. |
| Git (Debian) | Git 2.56.0, 2026-09-28 | Snapshot 1:2.47.3-0+deb13u1; Debian lists open unimportant issues including CVE-2024-52005. Signed Debian package chain; Debian security contact. No archive/deprecation/successor notice seen on project/release page. |
| Copier | 9.19.1, 2026-10-13 | Active, repository not archived; no deprecation/successor notice seen. Published trust/path/symlink advisories have fixes through 9.19.0, including GHSA-g3fv-fhjg-54xh. PyPI wheel SHA-256 pinned. Security page: "No security policy detected"; private vulnerability reporting link exists. Copier maintainers/release bot visible. |
| Betterleaks | Stable 1.10.0, 2026-11-04; v2 RC exists | Not archived; no deprecation notice seen. Policy: "Security updates are provided for the latest release only." Confidential contact in linked policy. Release bot and signing workflow visible. Actual checksum manifest Sigstore bundle and exact workflow identity verified; archive checksum verified. Three HIGH transitive version alerts need the binary triage described in ADR 0025; no published project advisory was returned. That is not proof of no vulnerabilities. |
| cosign | 3.1.4, 2026-10-20 | Active, not archived, no deprecation/successor notice seen. GHSA-fx35-mq7g-6g98 fixed in 3.1.3; Debian 2.5.0 rejected as verifier candidate. Security Response Committee contact in policy. Bootstrap binary hash from release metadata; signed bundles also published. The initial trusted hash is an explicit trust anchor, not independent proof of authorship. |
| Trivy | 0.76.2, 2026-11-05 | Active, no archive/deprecation/successor notice seen. Policy: "there is no supportability commitment"; private vulnerability reporting is the contact. Published advisories include compromised 0.69.4, Helm OOM before 0.71.0 and fixes through 0.72.0; candidate lies outside those ranges. Archive hash and actual Sigstore signature verified against the exact workflow identity. |
| pip (build only) | 26.3, 2026-11-02 | Distro build tool 25.1.1+dfsg-1 has open no-DSA issues. Current release explicitly warns untrusted-wheel installs are not safe. PSRT/distro contact applies. Signed distro package; absent from final image. No interpreter/venv installed on the host. |
| curl (build only) | 8.23.0, 2026-10-14 | Distro 8.14.1-2+deb13u7 has open no-DSA issues. Signed distro package; absent from final image. Project security disclosure route linked from changes page. No tool deprecation/archive/successor notice seen. |

The second PyPI wheel, jinja2-ansible-filters 1.3.2 (2022-06-30), is a transitive
Copier requirement missing from Debian. Its own GitLab page describes a port of
Ansible filters. Its PyPI wheel hash is recorded in scratch; no separate security
contact/release-maintenance commitment was established. This is an unresolved
maintenance fact, not an age-based automatic rejection. The other 12 direct
Copier libraries and their transitives come from signed Debian packages.

Python's current downloads page also carries a notice about an emSign root CA
removed from certifi, advising updates to related Python tools. The candidate
uses Debian's CA package, not an added PyPI certifi environment; the build-only
toolchain still needs its own vulnerability triage. Do not infer it is safe
merely because its final runtime omits pip and curl.

## Sources

- [Debian release lifecycle](https://www.debian.org/releases/), [security and reporting](https://www.debian.org/security/).
- [Python releases](https://www.python.org/downloads/), [PSRT and published advisories](https://www.python.org/dev/security/), [Debian Python tracker](https://security-tracker.debian.org/tracker/source-package/python3.13).
- [Git project and release](https://git-scm.com/), [Debian Git tracker](https://security-tracker.debian.org/tracker/source-package/git).
- [Copier project](https://copier.readthedocs.io/en/stable/), [release](https://github.com/copier-org/copier/releases/tag/v9.19.1), [security and reporting](https://github.com/copier-org/copier/security/policy), [advisories](https://github.com/copier-org/copier/security/advisories).
- [Betterleaks project](https://github.com/betterleaks/betterleaks), [stable release](https://github.com/betterleaks/betterleaks/releases/tag/v1.10.0), [security](https://github.com/betterleaks/betterleaks/security/policy), [advisories](https://github.com/betterleaks/betterleaks/security/advisories).
- [cosign release](https://github.com/sigstore/cosign/releases/tag/v3.1.4), [security](https://github.com/sigstore/cosign/security/policy), [advisories](https://github.com/sigstore/cosign/security/advisories).
- [Trivy project](https://github.com/aquasecurity/trivy), [release](https://github.com/aquasecurity/trivy/releases/tag/v0.76.2), [security](https://github.com/aquasecurity/trivy/security/policy), [advisories](https://github.com/aquasecurity/trivy/security/advisories).
- [pip releases and security warning](https://pip.pypa.io/en/stable/news/), [Debian pip tracker](https://security-tracker.debian.org/tracker/source-package/python-pip).
- [curl releases and disclosure route](https://curl.se/changes.html), [Debian curl tracker](https://security-tracker.debian.org/tracker/source-package/curl).
- [Filter project](https://gitlab.com/dreamer-labs/libraries/jinja2-ansible-filters), [PyPI release metadata](https://pypi.org/pypi/jinja2-ansible-filters/1.3.2/json).

No forge configuration, host installation, remote, push or publication was made.
These facts and open flags must be revisited before adopting the candidate.
