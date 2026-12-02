# 0025: Resolve candidate toolchain findings before adoption

Status: Withdrawn (owner, 2026-12-02)

## Context

The owner requires maintenance flags to be discussed and recorded before a
dependency is approved. Round 2b step 2 mandates a Debian-package Copier image
and the signed stable Betterleaks v1 release. A scratch-only candidate was built
and scanned before replacing any repository pins. The working toolchain remains
the earlier foundation; it has NOT passed the new standard.

## Evidence

Checked 2026-11-09. Debian identifies trixie as stable (13.7, 2026-09-12).
The container used the digest in the scan record and signed snapshots dated
20261108T000000Z. Python, Git and 12 of Copier's 13 direct libraries are Debian
packages: colorama, dunamai, funcy, Jinja2, packaging, pathspec, platformdirs,
plumbum, pydantic, pygments, PyYAML and questionary. Their transitive closure is
also Debian-packaged. The final candidate has 153 Debian binary packages in
the scanner inventory (including base packages), two PyPI wheels (Copier
9.19.1 and jinja2-ansible-filters 1.3.2), and two upstream binaries (Betterleaks
1.10.0 and Trivy 0.76.2). pip and curl are build-only distro tools; cosign 3.1.4
is a build-only upstream verifier. No venv or pre-commit environment is used.
Copier runs and pip check reports no broken requirements. Dependency resolution
is disabled; wheel-only installation requires the recorded SHA-256 hashes.

Betterleaks assets really include checksums.txt.sigstore.json. cosign verified
the checksum manifest with the exact release workflow identity and GitHub OIDC
issuer; then SHA-256 verified the Linux x64 archive. Trivy's archive and bundle
also verified. Verifier bootstrap hashes were checked against release metadata;
this hash trust anchor remains an explicit bootstrap trust assumption. Debian's
cosign 2.5.0 was not used: GHSA-fx35-mq7g-6g98 affects <=2.6.4 / <=3.1.2 and
is fixed in 2.6.5 / 3.1.3. Newer 3.1.4 was evaluated only in scratch.

Fresh Trivy data reported 383 package findings: 82 HIGH, 151 MEDIUM, 147 LOW,
3 UNKNOWN, 0 CRITICAL. These represent 186 distinct vulnerability identifiers,
including 28 distinct HIGH identifiers. Package duplication matters; 82 is not
82 distinct CVEs. Source: [sanitised scan provenance](../reference/round-2b-scan.json).
This was a container root-filesystem scan, including package metadata and Go
binaries, not a reachability analysis or a proof of runtime exploitability.

The verified Betterleaks binary carries three HIGH module-version findings:

| Module | Present | Fixed | Advisory |
| --- | --- | --- | --- |
| compress | 1.18.6 | 1.18.7 | CVE-2026-63209; S2 dictionary processing |
| x/crypto | 0.53.0 | 0.55.0 | CVE-2026-56854; SSH server authentication |
| x/text | 0.39.0 | 0.41.0 | CVE-2026-56851; PRECIS Nickname profile |

The upstream advisories confirm affected-version ranges. Follow-up triage inspected the verified Linux x64 binary's Go function-name
table, including names retained for inlining. No SSH or PRECIS package names
were present; S2 is present but NewDict and Dict.Encode are absent. This is
evidence against those three advisory paths applying to that exact binary,
not a claim that the scanner has three exploitable vulnerabilities. The custom
inspection is not a full call-graph analysis; arm64 was not inspected. These
three version matches alone are not sufficient reason to stop or reject the
scanner. No broad vulnerability waiver was made. Debian also lists open Python 3.13
issues marked "vulnerable (no DSA)". Its CVE-2026-82049 note says "Minor issue",
despite the scanner's HIGH severity; vendor context needs per-finding triage.
The candidate also retained an older base zlib with a snapshot fix available;
upgrading base packages to the snapshot is an ordinary next build correction,
but does not resolve all distro issues. The remaining distro findings still
need triage and an owner discussion; zero-CVE purity is not the standard.

## Proposed decision

Do not approve the candidate as clean. Complete affected-symbol triage and
reconcile the remaining distro severity/backports with the owner. The owner
rule says "Everything else is a flag discussed with the owner and recorded in
an ADR"; automatic rejection applies only to archived/deprecated projects,
not to every vulnerability version match. Prefer a patched,
signature-verified stable v1 release if the findings apply. If upstream is not
fixed, bring the owner a scoped exception ADR with exact IDs, reachable paths,
isolation, review date and removal condition, or an explicitly authorised
rebuild of stable v1 with reviewed dependency changes. No switch to v2 RC,
different scanner, unstable distro or blanket vulnerability suppression.

## Alternatives requiring the owner

1. Continue per-finding triage and consider narrow documented exceptions where
   evidence establishes non-applicability or acceptable isolated risk.
2. Wait for patched signed upstream/distro packages; retain the committed
   foundation and finish the ordered implementation after a new check.
3. Authorise rebuilding stable v1 dependencies, with a new provenance model;
   this no longer uses the upstream release binary unchanged.

## Consequences

Step 2 is not complete. Its recipes/runtime/hook candidates remain in builder
scratch, not the approved repository toolchain. The three Betterleaks version
alerts are not treated as demonstrated vulnerabilities; the unresolved
maintenance discussion concerns the remaining candidate findings and approval
policy, not an automatic refusal to use Betterleaks. Step 3 and milestones 4–7 were
not started in the repository because the brief requires this order and says
to stop at a committed working point when a step cannot be finished. The
foundation tests pass; its complete make check still fails closed without the
legacy scanner. This is a review checkpoint, not release readiness.

## Primary sources

- [Debian releases](https://www.debian.org/releases/) and [security](https://www.debian.org/security/).
- [Copier release](https://github.com/copier-org/copier/releases/tag/v9.19.1), [advisories](https://github.com/copier-org/copier/security/advisories), [security policy status](https://github.com/copier-org/copier/security/policy).
- [Betterleaks v1.10.0](https://github.com/betterleaks/betterleaks/releases/tag/v1.10.0), [release config](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/.goreleaser.yml), [security policy](https://github.com/betterleaks/betterleaks/security/policy).
- [Compression advisory](https://compress/security/advisories/GHSA-259r-337f-4rfw), [Go SSH advisory](https://pkg.go.dev/vuln/GO-2026-6303), [Go text advisory](https://pkg.go.dev/vuln/GO-2026-6629).
- [Debian Python issues](https://security-tracker.debian.org/tracker/source-package/python3.13), [specific severity context](https://security-tracker.debian.org/tracker/CVE-2026-82049), [pip issues](https://security-tracker.debian.org/tracker/source-package/python-pip), [curl issues](https://security-tracker.debian.org/tracker/source-package/curl), [Git issues](https://security-tracker.debian.org/tracker/source-package/git).
- [Cosign 3.1.4](https://github.com/sigstore/cosign/releases/tag/v3.1.4), [advisories](https://github.com/sigstore/cosign/security/advisories), [security contact](https://github.com/sigstore/cosign/security/policy).
- [Trivy 0.76.2](https://github.com/aquasecurity/trivy/releases/tag/v0.76.2), [advisories](https://github.com/aquasecurity/trivy/security/advisories), [security contact](https://github.com/aquasecurity/trivy/security/policy).

## Status note (2026-12-02)

The Copier candidate was never adopted. [ADR 0028](0028-ai-creation-route.md)
replaced Copier with the interview and fixed-file creation process.
[ADR 0031](0031-betterleaks-new-maintenance-flag.md) records the separate
Betterleaks decision and the scope of the earlier dependency-alert evidence.
[ADR 0034](0034-betterleaks-v1-10-1-and-personal-rules.md) records the current
v1.10.1 pin. This proposal remains a historical maintenance checkpoint.

The owner withdrew this proposal on 2026-12-02.
