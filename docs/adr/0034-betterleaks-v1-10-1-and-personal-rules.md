# 0034: Update Betterleaks and isolate personal rules

Status: Accepted (owner, 2026-11-25)
Supersedes: 0006, 0027, 0031, 0033
Superseded-by: 0035

## Context

This supersedes the pin portion of ADR 0031 and resolves Proposed ADR 0033.
The known secret-detection limit, the three earlier dependency-alert decisions
and their re-check triggers remain. The owner confirmed the round-2i two-run
and user-run helper design, then authorized continuation after the advisory stop.

## Fresh maintenance evidence (2026-11-25)

- The [project](https://github.com/betterleaks/betterleaks) is not archived;
  no project-wide deprecation or EOL notice was observed. Its
  [v1 README](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/README.md)
  identifies the Gitleaks developers, including its original author, as
  maintainers, and Aikido Security as supporter. It recommends maintaining
  a separate configuration rather than extending upstream defaults.
- [Releases](https://github.com/betterleaks/betterleaks/releases) list
  [v1.10.1](https://github.com/betterleaks/betterleaks/releases/tag/v1.10.1),
  2026-11-12, as latest stable; v2.0.0-rc.14 remains a pre-release.
  The only v1.10.1 changelog entry fixes brotli CVE-2026-111497. The
  [module file](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/go.mod)
  has brotli 1.2.7. The release publisher is github-actions.
- The [security policy](https://github.com/betterleaks/betterleaks/security/policy)
  says: "Security updates are provided for the latest release only."
  Confidential reports go to the Zach address at Aikido shown there.
- [GHSA-93cv-92xc-php5](https://github.com/betterleaks/betterleaks/security/advisories/GHSA-93cv-92xc-php5),
  published 2026-11-18, high severity, covers execution through attacker-set
  local Git textconv configuration. Affected versions are before v1.10.0;
  patched version is v1.10.0. Neither pin is in range. The owner accepts
  continuation on that basis. No scan may pass `--trust-local-git-config`;
  tests cover scanner commands so default Git configuration isolation stays on.
- The earlier dependency matches remain in the module file: compress 1.18.6,
  x/crypto 0.53.0 and x/text 0.39.0. Fresh reads of the
  [compression advisory](https://github.com/klauspost/compress/security/advisories/GHSA-259r-337f-4rfw),
  [SSH report](https://pkg.go.dev/vuln/GO-2026-6303) and
  [PRECIS report](https://pkg.go.dev/vuln/GO-2026-6629) retain fixes 1.18.7,
  0.55.0 and 0.41.0 respectively. ADR 0031's acceptance and the limits of
  ADR 0025's x64 symbol inspection still apply; no fresh binary call-graph
  assessment, arm64 inspection or complete automated OSV/CVE inventory is claimed.
- The [tagged release configuration](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/.goreleaser.yml)
  signs `checksums.txt` with a cosign Sigstore bundle. Signature verification
  is NOT RUN. The official
  [checksum file](https://github.com/betterleaks/betterleaks/releases/download/v1.10.1/checksums.txt)
  was read as text directly after the web reader refused that URL:

| Linux archive | SHA-256 |
| --- | --- |
| betterleaks_1.10.1_linux_x64.tar.gz | `c174b42d7aa60caf58c0c3e555c0e4bed01fe6b0d99a412bce777b5af4ce913e` |
| betterleaks_1.10.1_linux_arm64.tar.gz | `62a63199f9f61a6b5e5a6f58f048493db20fbc8c770014f4d903a4d97886e1bf` |

## Decision

Use v1.10.1, preserving upstream secret rules unchanged. The first run uses
only those rules. The second explicitly selects a minimal personal-rules file,
without `[extend]`, filters, validators or keywords. This avoids inheriting
upstream's defective placeholder filter. Missing rules or scanner fail closed;
empty rules warn every run. Findings expose only rule ID, file and line.
No source text or value is printed and no report file is written to disk.
The user alone runs the interactive helper, outside every repository.

## Options and costs

1. Chosen: two runs with one pinned scanner and a standard-library helper.
   No service fees or additional dependency; two scans cost more CPU. Exit
   requires reviewing the adapter and converting the private rules locally.
2. Extend upstream defaults. Less scanning, but inherits the global filter
   when no replacement is set; correcting it adds local policy divergence.
3. Retain literal matching. Less adapter work, but lacks the chosen
   case-insensitive rules and history integration. Exit postpones this work.

## Consequences

The [v1 config loader](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/config/config.go)
loads explicit rules without automatically adding defaults, and inherits the
extension's global filter when the extending file has none. The
[command source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/cmd/root.go)
supports a JSON report to stdout with `--report-path -`; the adapter captures
it and stderr. Redaction alone cannot hide surrounding source text.
See the [configuration guide](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/docs/config.md).

The [v2 migration guide](https://raw.githubusercontent.com/betterleaks/betterleaks/v2.0.0-rc.14/docs/v2_migration.md)
rejects legacy/unknown fields, renames secretGroup and changes inheritance.
The minimal id/description/regex form uses none of those changed fields, so
it needs no format migration according to that guide. This is source evidence,
not a v2 runtime test or permission to adopt a release candidate.
Re-check on each update, stable fix 415, v2 stable and the chosen scan schedule.
Runtime evidence and unrun checks are reported separately; hashes are not signatures.

### Implementation clarification, 2026-11-25

The confirmed two-run/helper decision replaces ADR 0006's literal-file format
and initialization method and ADR 0027's starter initialization method. The
outside-repository boundary, generic category guidance, missing-file refusal,
empty-file warning and user storage choice remain. Their bodies are retained.
The personal adapter refuses target-local scanner ignore files rather than
accepting their suppressions; inline allow comments are disabled for that run.
This preserves the chosen personal rules without changing upstream secret rules.
