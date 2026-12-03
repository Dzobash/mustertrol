# Known issues

This page lists what a user can hit today: current limitations with an issue,
and permanent accepted limits. Open work is tracked in
[GitHub issues](https://github.com/Dzobash/mustertrol/issues) and the
[roadmap](../roadmap.md). Fixed findings, round narratives and version history
are not repeated here; they stay in the round records listed in the
[history index](history-index.md) and in Git history. "Affected" names the
template versions that show the limit; the current template version is
`0.1.0-dev.11` (see the [manifest](../../template/manifest.json)).

A pass never proves the absence of secrets or personal data. Fixes need a
reproducing check. Never weaken a refusal to turn an unavailable check into a
pass.

## Current limitations

<a id="round-2t-metadata-coverage-limits"></a>

| Symptom | Affected | Workaround | Issue |
| --- | --- | --- | --- |
| The metadata check misreads some PDF structures: dictionary comments, a slow `/T(` flood, `#xx` escapes in `/Encrypt`, `/Prev`, `/XRef` and `/Filter`, inflate/predictor/ratio edge cases, stream keyword boundaries, annotations with an indirect `/Subtype`, a clean `/DCTDecode` JPEG with an indirect `/Length` | Metadata check (round-2t onward, including `0.1.0-dev.11`) | Export a clean copy from your PDF program and review PDFs by hand; unreadable structures fail, but escaped names and indirect annotation subtypes can be missed | [#56](https://github.com/Dzobash/mustertrol/issues/56) |
| A clean ASCII PDF can fail the generic text-formatting check (trailing spaces or no final newline) | All | Keep the ASCII PDF out of the repository until fixed; a PDF with binary (non-UTF-8) bytes, such as compressed streams, is not text-checked | [#57](https://github.com/Dzobash/mustertrol/issues/57) |
| Duplicate ZIP entries, ZIP expansion cost, very large `document.xml` parts and strict OOXML namespaces are not handled well | Same | Re-save the document in the standard Office format; keep archives small | [#58](https://github.com/Dzobash/mustertrol/issues/58) |
| XMP prefix variants, PNG `caBX` (C2PA) chunks and GIF trailing bytes are not modelled; a big-endian orientation-only Exif segment always fails | Same | Re-export the image; use `make strip-metadata` where cleanup is offered | [#59](https://github.com/Dzobash/mustertrol/issues/59) |
| Not checked: visible document text, plain ZIP contents, SVG data-URI images, video/audio, non-standard PDF Info keys (for example `/Company`), inline images in PDFs (scanned-image streams only WARN). PDF cleanup is not offered. Commit and tag message bodies get no tier-3 scan | Same | Review these by hand before pushing; export a clean PDF copy | [#60](https://github.com/Dzobash/mustertrol/issues/60) |
| Low findings in the helpers and reports: part and Info-key names can appear in the place field; backup chmod order; Ctrl-C held during a helper save is dropped; WARN-only pushed files still print a fix line; line translators use Python `strip()` where Go's `TrimSpace` differs on `\x1c`–`\x1f` | Same | Re-run the helper after an interrupted save ([personal rules](../../template/files/docs/reference/personal-rules.md)) | [#61](https://github.com/Dzobash/mustertrol/issues/61) |
| External link availability, Python style checks and dependency licence/vulnerability scans are NOT RUN | All | Check external links by hand before publishing | [#63](https://github.com/Dzobash/mustertrol/issues/63), [#39](https://github.com/Dzobash/mustertrol/issues/39), [#40](https://github.com/Dzobash/mustertrol/issues/40) |
| The offline Markdown link checker models a documented subset; a case outside it can pass unnoticed | All | See [checks](checks.md#supported-markdown-subset) | [#64](https://github.com/Dzobash/mustertrol/issues/64) |
| Copied file and documentation volume is an open usability concern; no new kickoff trial has assessed it | All | None | [#18](https://github.com/Dzobash/mustertrol/issues/18), [#31](https://github.com/Dzobash/mustertrol/issues/31), [#50](https://github.com/Dzobash/mustertrol/issues/50) |
| Only the Claude and Gemini adapters exist; tool files alone never enforce command boundaries | All | Review other tools' behaviour by hand | [#21](https://github.com/Dzobash/mustertrol/issues/21), [#23](https://github.com/Dzobash/mustertrol/issues/23) |
| A template version string alone does not identify the source of an older copy; no release tags exist yet | Copies made before `round-2s-v1`; all copies (tags) | Use UPDATING §1's candidate comparisons; new Git-based copies record `template_commit` | [#34](https://github.com/Dzobash/mustertrol/issues/34), [#37](https://github.com/Dzobash/mustertrol/issues/37) |
| Not yet executed: hosted kickoff, repeat kickoff trial, live enforcement, forge CI and enforcement in a generated repository, language setup and logging instrumentation, a real update trial of the guide, `make privacy-init` with a real user | All | None; each is NOT RUN, not passed | [#36](https://github.com/Dzobash/mustertrol/issues/36), [#34](https://github.com/Dzobash/mustertrol/issues/34), [#38](https://github.com/Dzobash/mustertrol/issues/38) |
| Forge files are not shipped; scheduled scans stay the user's choice | All | Configure your forge yourself | [#28](https://github.com/Dzobash/mustertrol/issues/28), [#29](https://github.com/Dzobash/mustertrol/issues/29), [#17](https://github.com/Dzobash/mustertrol/issues/17) |

The older `metadata_files` and `tier3_files` ADR checks still search the whole
ADR for an accepted status and read the working tree, unlike `published_blobs`
([ADR 0052](../adr/0052-exempt-exact-published-blobs.md)); tightening them the
same way is open.

### T2-5: Conservative ignore-negation check

Issue [#62](https://github.com/Dzobash/mustertrol/issues/62). Affected: every
version since the required-ignore check (round-2s). The check compares a
negation's last path component with the protected names and does not model
parent-directory exclusion or the file-versus-directory distinction, so some
harmless path-scoped exceptions are refused. For example `docs/` followed by
`!docs/.env` cannot reopen the child in Git while its parent stays ignored,
yet the check rejects it. Workaround: remove the ineffective exception and
rerun; keep all six required lines; never re-include real env files. A safely
named sample such as `!docs/.env.example` is accepted.

### G1: Unpinned images outside FROM (medium, deferred)

Issue [#8](https://github.com/Dzobash/mustertrol/issues/8) (closed by
[ADR 0054](../adr/0054-freeze-container-runner-and-keep-audit-records.md); the
runner is revisited with [#37](https://github.com/Dzobash/mustertrol/issues/37)).
Affected: the development container runner only, not shipped to consumers.
Its `pinned_bases()` check accepts image references outside ordinary FROM
lines (`COPY --from=<image>:latest`, `RUN --mount=…,from=<image>:latest`, a
heredoc end marker ending in a backslash that swallows a following `FROM`).
These are parser acceptance findings; no engine was run to prove a pull.
Owner decision 2026-11-09: not fixed; the runner was frozen by
[ADR 0054](../adr/0054-freeze-container-runner-and-keep-audit-records.md) (2026-12-02). The
[container approval gate](../../AGENTS.md#container-boundary-round-2c) stays
open: every pull, build and run needs explicit owner approval naming image and
purpose. Fake-engine tests do not close it. G2 (an untested redundant base
check) and G3 (Git boundaries around temporary privacy files) are grouped with
it.

## Permanent accepted limits

These are design boundaries, not defects; each has a workaround or a reason.

<a id="kickoff-trial-1-k1k5-fixed"></a>

- **Kickoff evidence.** The only kickoff trial was local with blank synthetic
  personal rules (about 10 minutes to a first passing `make check`); it
  proves no protection of real personal data. Real-user and hosted trials are
  [#38](https://github.com/Dzobash/mustertrol/issues/38) and
  [#36](https://github.com/Dzobash/mustertrol/issues/36).
- **S1: Betterleaks secret filter** ([ADR 0031](../adr/0031-betterleaks-new-maintenance-flag.md),
  [ADR 0034](../adr/0034-betterleaks-v1-10-1-and-personal-rules.md)). The
  unchanged upstream filter can miss secrets containing `false`, starting
  with `true` or ending with `null`, in any case. The owner accepted using
  upstream rules as shipped on 2026-11-10. Re-check on every scanner update.
- **Tier-3 is heuristic.** URLs, single-label hosts and encoded data need
  human review; unfilled starter patterns warn and protect no real identity.
- **Privacy rules.** The user alone runs the helper; empty rules protect
  nothing; matching is case-insensitive with ASCII word boundaries, so
  substrings inside larger tokens are not covered; legacy literal files must
  be converted explicitly ([ADR 0037](../adr/0037-direct-personal-history-and-ignore-entries.md)).
- **Scan scope.** Unreachable objects not explicitly pushed and reflogs are
  outside the claim. Git notes (`refs/notes/*`) are scanned only on manual or
  creation scans and notes-ref updates; a branch-only update does not add them.
  Author, committer and tagger name/e-mail fields are not scanned (review
  them separately), and other headers (custom, `gpgsig`) are out of scope.
- **Old findings.** Findings already on a push target, and a first push's old
  tier-3 values, need an owner-approved rewrite or an ADR 0051/0052 exemption.
  Metadata in commits an updated branch already had is not checked again.
- **Unsupported media.** Old binary Office formats and unsupported photos
  fail; convert them first.
- **Message-scan stops.** Invalid UTF-8, NUL in message text, non-UTF-8
  encoding headers and objects over 8 MiB stop as NOT RUN (`UTF-8` and
  `utf8` are accepted).
- **Git versions.** The message reader needs Git 2.36 or newer. The
  `published_blobs` exemption ([ADR 0052](../adr/0052-exempt-exact-published-blobs.md))
  also needs Git 2.45 or newer and a successful `git version` probe, otherwise
  no exemption applies and the check reports NOT RUN. The development gate
  needs 2.45. Checks are tested on Git 2.56.1; testing on 2.36 is NOT RUN.
- **Platforms and maturity.** Linux only; macOS untested, Windows
  unsupported. Deployments, restores and live container checks are NOT RUN.
  Higher-maturity gates are unimplemented and fail closed.
- **Scope of the template.** Fixed language stacks and the consumer container
  module are not part of the template ([ADR 0028](../adr/0028-ai-creation-route.md),
  [ADR 0054](../adr/0054-freeze-container-runner-and-keep-audit-records.md)).
  Tool files alone never enforce data permissions.
- **Worktree fingerprints.** A worktree `<file>:<rule>:<line>` secret
  dismissal also dismisses that file/rule/line in history patches across
  commits. Use a commit-qualified fingerprint to dismiss one commit. See the
  [scanner details](../../template/files/docs/reference/scanner-details.md#worktree-secret-dismissals-in-depth).
- **Upstream skips (S3).** Class (b) name rules (lock files, vendored or
  generated trees, environment and library paths) keep upstream skips, and no
  check establishes coverage of encoded, archive or binary content
  ([ADR 0042](../adr/0042-close-text-scan-skip-paths.md)).

### Upstream name rules, small archives and TMPDIR (S4)

Scanner findings after [ADR 0043](../adr/0043-scan-copy-canary-and-scanner-stop.md)
become issues, not entries here, unless they are high severity or a silent
whole-tier pass.

- **History names.** Tier 1 does not secret-scan history patches of text files
  named like images, fonts, documents, `.bin` or `.gem` (upstream's path
  allowlist); `make check` still scans their current content. If such a file
  once held text that was later changed or deleted, review
  `git log -p --all -- <file>` by hand before pushing and treat a secret found
  there as leaked.
- **Small archives.** A small real archive with no NUL byte in its first 8,000
  bytes is scanned as text and not unpacked. Unpack it and scan the members,
  or review them by hand.
- **Path substrings.** `gitleaks.toml`, `verification-metadata.xml` and
  `Database.refactorlog` match anywhere in a path (the last pattern's dot
  matches any character). Tier 1 will not scan a matching path: rename it or
  review it by hand.
- **Unread scan copy.** `tier 1 NOT RUN: scanner did not read the scan copy
  (check TMPDIR)` means `TMPDIR` lies under a dependency or virtual-environment
  folder (`node_modules/`, `venv/lib/`) or its path contains one of the names
  above or `*.dist-info`. Point `TMPDIR` at an ordinary temporary directory and
  rerun. That stop is not a pass.
