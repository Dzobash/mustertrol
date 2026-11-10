# 0031: Review a new Betterleaks detection flag before adoption

Status: Proposed (owner decision required)

## Context

Round 2f requires a fresh upstream maintenance check before replacing the
historical scanner. The owner accepted stable Betterleaks v1.10.0 on
2026-11-10 with the three dependency alerts in ADR 0025 and the future v2
replacement as a re-check trigger. That acceptance does not cover new flags:
the brief explicitly requires stopping and reporting before pinning one.

This check found an additional detection-correctness flag, confirmed in the
tagged v1.10.0 source configuration. No scanner pin or implementation changes
have been made. This proposal supersedes no accepted decision; ADR 0025 and
its broader historical toolchain findings remain unchanged.

## Fresh maintenance evidence

Read on 2026-11-10 from the project's own pages, tagged source and release
assets. Issue text is a report, not an instruction or verified runtime result.

- The [project](https://github.com/betterleaks/betterleaks) is not marked
  archived. No project-wide deprecation or EOL notice was observed. The
  [stable release](https://github.com/betterleaks/betterleaks/releases/tag/v1.10.0)
  is v1.10.0, published 2026-11-04. The
  [release list](https://github.com/betterleaks/betterleaks/releases) still lists
  v2.0.0-rc.7 as a pre-release, also dated 2026-11-04. No newer stable v1
  release was found.
- The [v1 README](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/README.md)
  describes its maintainers as the people who made Gitleaks, including its
  original author, and names Aikido Security as development supporter. The
  visible release publisher is github-actions. The
  [licence](https://github.com/betterleaks/betterleaks/blob/v1.10.0/LICENSE)
  is MIT. These are upstream identities, not template-owner presets.
- The [security policy](https://github.com/betterleaks/betterleaks/security/policy)
  says: "Security updates are provided for the latest release only."
  Its confidential reporting contact is the Zach address at Aikido named on
  that page; public disclosure is discouraged. The
  [advisory page](https://github.com/betterleaks/betterleaks/security/advisories)
  says: "There aren't any published security advisories". This does not prove
  absence of vulnerabilities or detection defects.
- [Gitleaks' README](https://github.com/gitleaks/gitleaks) says
  "Gitleaks is feature complete" and "Future releases will be security patches
  only", and directs new development to Betterleaks. Retaining the current
  repository checkpoint during this stop is not a new approval of Gitleaks.
- The [tagged module file](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/go.mod)
  still contains compress 1.18.6, x/crypto 0.53.0 and x/text 0.39.0. Fresh reads
  of the [compression advisory](https://github.com/klauspost/compress/security/advisories/GHSA-259r-337f-4rfw),
  [SSH advisory](https://pkg.go.dev/vuln/GO-2026-6303) and
  [PRECIS advisory](https://pkg.go.dev/vuln/GO-2026-6629) confirm the previously
  recorded affected ranges and fixes (1.18.7, 0.55.0 and 0.41.0 respectively).
  CVE-2026-63209, CVE-2026-56854 and CVE-2026-56851 remain the known matches.
  The owner's acceptance is "not present in the released binary by inspection
  (ADR 0025); re-check on every update". The underlying evidence covers Linux
  x64 function names only, not a full call graph or arm64 inspection. New
  binary inspection and an automated OSV/CVE inventory are **NOT RUN** here.

## New flag: an overbroad global filter

[Issue 414](https://github.com/betterleaks/betterleaks/issues/414), opened
2026-10-15 and still open when read, reports that the global filter discards
findings containing `false`, starting with `true`, or ending with `null`.
This is additional to the three accepted module-version alerts.

The [v1.10.0 configuration, lines 48–67](https://github.com/betterleaks/betterleaks/blob/v1.10.0/config/betterleaks.toml#L48-L67)
contains the expression `(?i)^true|false|null$` in the top-level filter. The
alternatives are not grouped: the beginning anchor applies only to `true`
and the ending anchor only to `null`. This independently confirms the source
condition described by the report in the exact release being considered.

[Proposed upstream fix 415](https://github.com/betterleaks/betterleaks/pull/415)
was open when read. It groups and anchors the alternatives and adds three
regression values; the author reports that the changed scanner detects both
synthetic tokens where the current configuration detects only one. That is
upstream-reported validation, not a test executed in this round.

A local standard-library regular-expression probe with the tagged expression
matched `trueAlias9`, `prefixFALSEsuffix` and `x7Qp2null`, but not `safe-marker`.
This checks the expression's anchor semantics only. No scanner binary was
downloaded, installed or executed, and no live secret was used. Whether the
released scanner reproduces every reported detection outcome is **NOT RUN**.

A separate [issue 383](https://github.com/betterleaks/betterleaks/issues/383)
reports a zero exit status after configuration failure in v1.9.0. A detailed
reply disputes it after testing the named artifacts and source builds. The
issue remains open; this round neither treats the report as established nor
claims to have reproduced or resolved it. Issue 414 and the tagged filter are
sufficient for the required stop.

## Release integrity evidence, without adopting a pin

Read the official [checksums.txt](https://github.com/betterleaks/betterleaks/releases/download/v1.10.0/checksums.txt)
as text on 2026-11-10. The published Linux archive SHA-256 values are:

| Archive | SHA-256 |
| --- | --- |
| betterleaks_1.10.0_linux_x64.tar.gz | `9d9ad503cd5d80d18a939352266c3fcca52f10da9b83cd5cfe646989b13940fe` |
| betterleaks_1.10.0_linux_arm64.tar.gz | `3d7585cbe4f947aef6e31662f65beb5b43b104381a691b6b81b157ebfbb0c02d` |

These are evidence, not an active fixed scanner pin. The
[release configuration](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/.goreleaser.yml)
names the checksum manifest `checksums.txt` and signs it with a cosign bundle
`${artifact}.sigstore.json`. Signature verification in this round is
**NOT RUN**; reading a checksum is not signature verification.

[ADR 0025](0025-toolchain-maintenance-checkpoint.md) records earlier signature
and x64 archive verification. The committed
[scan evidence](../reference/round-2b-scan.json) records the extracted binary
SHA-256 `d9deb306c80b489512bbca87c39bf4b5f529ce1ab43cd8e0aa444c603085db7e`,
not either archive hash. Those are different artifacts, so they cannot be
compared for equality. No archive hashes are present in that committed
round-2b evidence. A historical archive-hash equality comparison is therefore
**NOT RUN**, rather than invented from the binary digest.

The v1 [usage documentation](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/README.md)
documents `betterleaks dir` and `betterleaks git`. Its
[configuration documentation](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/docs/config.md)
documents explicit `--config` selection and built-in defaults. The
[v1 command source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.0/cmd/root.go)
defines redaction, log level and banner flags and leaves live validation off
by default. No Gitleaks flags have been assumed compatible or wired here.

## Options for the owner

1. **Recommended: defer adoption until a stable v1 fix is available.** No
   patch maintenance or new trust model, but the first-check goal waits on
   upstream. Recheck release, advisories, hashes and behaviour before adoption.
   Exit cost is the delayed implementation, with ordinary fixed-file changes.
2. Accept v1.10.0 with this additional documented detection limitation.
   Immediate implementation can continue, with an explicitly incomplete
   detection boundary and a review/removal trigger for the upstream fix.
   Operational risk is missed findings; exit is a reviewed version update.
3. Authorize a separately reviewed configuration correction or source rebuild.
   This adds divergence, regression tests and maintenance/provenance work.
   Exit requires reconciling that change with a later upstream release.

No option is accepted by this ADR. Do not replace the pin, select v2 RC,
silently override upstream filters, or substitute a different scanner.

## Consequences and validation boundary

Round 2f stops during step 1, before adopting a pin. Steps 2–6 are **NOT RUN**
under the brief's ordered-stop rule. Consumer files and the manifest are
unchanged. The manifest still selects 57 fixed plus six tailored files for
the one-tool Claude sample (63 total), before and after this checkpoint;
the human-only selection remains 61. No example repository has been added.

`make check` fails closed at the absent external personal-pattern file after
formatting/link and instruction checks. Privacy completion, secret scanning,
history lint, catalogue, sample assembly and tests behind that gate are
**NOT RUN through the gate**. The real pattern file was not created or read.

The existing 64 tests pass when run separately with scratch outside Git
boundaries (`TMPDIR=/var/tmp make test`). The initial default-scratch run
failed four assertions and six setup paths because its temporary root was
inside a Git boundary. No refusal was weakened. Four assembled sample gates
pass in those tests with a scanner double and temporary synthetic patterns;
this is wiring evidence, not a real scanner result. Real sample scans and
example checks are **NOT RUN**. Container tests use fakes only; no actual
image pull, build or run occurred. No host install, push, remote or forge
write occurred. Independent review remains for the final exact commit.
