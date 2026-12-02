# 0041: Pad scanner text inputs and preserve original lines

Status: Accepted (owner's round-2o brief, 2026-11-29)
Amends: 0039, 0040

## Context and sources

This amends [ADR 0040](0040-scoped-history-message-bodies.md) for message
transport, encoding and mergetag scope, and extends worktree text handling.
[ADR 0039](0039-merge-patches-and-pushed-objects.md)'s patch scopes remain;
its Git minimum becomes 2.36. Scanner pin and upstream secret rules stay unchanged.

Round-2n review reproduced valid UTF-8 messages silently skipped by Betterleaks
v1.10.1 in directory mode when their first bytes resembled a binary file type.
The same gap affected worktree text. The tagged [file source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/sources/file.go)
checks the first chunk with `h2non/filetype` and returns without fragments for
an `application` MIME type (`fileFragments`, lines 410–428). `ScanBinary` is not
exposed by a CLI switch at this pin. Git patch text does not use this sniffing.
Examples include SQLite, MZ, PDF, PostScript, BZh, ar, MSCF, Cr24, ZIP and tar's
`ustar` at byte 257. Therefore ADR 0040's preflight claims did not establish that
valid message text actually reached detection.

The tagged [command source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/cmd/root.go)
loads ignores additively from `--gitleaks-ignore-path` (default `.`) and the scan
target (lines 425–445). Within each directory `.betterleaksignore` is preferred
over `.gitleaksignore`. The [detector](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/detect/detect.go)
normalizes path backslashes and matches path/rule/line fingerprints. Real-binary
results and their provenance are in [round-2o validation](../reference/round-2o-validation.md).

## Decision: text padding and line mapping

Before every validated commit, annotated-tag and embedded mergetag message,
and every Git-text worktree file, add a fixed line of 511 ASCII spaces plus
one newline (512 bytes). Git-text means no NUL in the first 8,000 bytes. The
padding exceeds the 262-byte signature prefix and carries no fixture findings.
Both tiers receive the same padded input. Repository content is never rewritten.

`scanner.PADDING_LINE` is the single production constant; the message adapter
imports it. Worktree copies with a NUL in the prefix are unchanged and retain
upstream's binary handling, including possible skips. Their line numbers are
unshifted. For padded inputs, report lines are reduced by one; any finding on
the padding line fails closed as a scanner report error. This addresses the
reproduced text skip, not all detection, encoding, archive or binary limitations.

## Decision: original-line secret dismissals

Owners keep using original lines in the preferred repository ignore file.
Worktree entries are `<relative-file>:<secret-rule-ID>:<original-line>`, with
exact relative paths (no leading `./`) and positive decimal lines without leading
zeros. The adapter selects eligible scanned paths, shifts padded files by one,
and writes absolute scan-copy fingerprints to a private generated ignore file.
Tier 1 gets that file through `--gitleaks-ignore-path`. Its target stays absolute,
so untranslated relative entries loaded from the target cannot match those
fingerprints. Unpadded files keep their original lines. Wrong file, rule or line
does not dismiss a finding. Unsafe/unreadable worktree ignore inputs fail closed.

Message entry forms are:

```text
commit-message/<full-object-ID>:<secret-rule-ID>:<message-line>
tag-message/<full-object-ID>:<secret-rule-ID>:<message-line>
mergetag-message/<full-commit-ID>:<secret-rule-ID>:<embedded-message-line>
```

Message entries are translated into padded relative message paths in a separate
private generated ignore file. A mergetag entry expands across the embedded
messages of the enclosing commit: it dismisses matching secret rule/line findings
in every such message. Other rule/line/commit combinations are unaffected.

Generated ignore/config/message files are 0600 under 0700 temporary directories,
outside the repository, and removed afterwards. No scanner report is saved.
Personal scans retain their own ignore-entry preflight and
`--ignore-gitleaks-allow`; they do not load repository dismissals. Tier 2 never
gets the generated secret ignore path. Repeated refusal of the same ignore entry
by patch and message runs produces one summary diagnostic.

The two translators deliberately remain separate. Worktree translation filters
canonical entries, preserves undecodable filename bytes via surrogate escape,
selects scanned files and emits absolute paths. Message translation uses strict
text decoding, preserves unmatched entries and expands mergetag aliases into
relative paths. Combining these parsers would change existing acceptance or
failure behavior. Sharing the padding constant needs no parser change.

## Decision: decoding, mergetags, notes and other headers

A commit or tag `encoding` header other than case-insensitive `UTF-8` or `utf8`
stops as NOT RUN before either message tier, even if its bytes decode as UTF-8.
This includes ISO-2022-JP and ISO646-DE. Embedded mergetag objects receive the same
check. Invalid UTF-8, NUL-containing messages and objects above 8 MiB also stop
as NOT RUN. Empty messages are valid input.

Each scoped commit contributes the message of every `mergetag` header to both
tiers. Findings say `mergetag message`, identify the enclosing commit by its
validated 12-digit ID and name the line inside that embedded message. Author,
committer and tagger identity fields remain unscanned. Other non-identity headers,
such as custom and `gpgsig` headers, remain outside scope; inspecting `encoding`
for support does not scan header content.

Notes under `refs/notes/*` are scanned as patches when those refs are in scope:
manual all-local-ref scans, creation scans and notes-ref updates. Branch-only
updates do not add notes refs. Reflogs and unreachable objects not explicitly
pushed remain outside scope. Per-ref update exclusions are still separate;
identical update pairs are deduplicated, not pairs sharing only a local ID.

One isolated `git cat-file --batch-command` process reads message objects per
run, checking type and size before requesting a body. This needs Git 2.36 or
newer, which [introduced the mode](https://raw.githubusercontent.com/git/git/v2.36.0/Documentation/RelNotes/2.36.0.txt).
An unavailable command or malformed report fails closed; NOT RUN is never PASS.

## Options, costs and exit

1. Chosen: pad private text inputs, map lines and translate secret ignores. No
   dependency or scanner-rule change. Temporary copies gain 512 bytes per padded
   input; translation and reports gain bookkeeping. Exit requires a reviewed
   adapter and compatibility evidence for existing original-line ignores.
2. Rebuild or replace the scanner, or change its upstream rules. Larger trust and
   migration work; outside this round's approved scope.
3. Keep passing raw text. Lower adapter cost but retains the reproduced false
   pass; rejected by the owner.

The existing personal-rule isolation, accepted upstream secret-filter limit and
container approval boundary remain. Local synthetic checks do not establish real
owner-data, hosted enforcement, deployment or restore results. No download,
install, engine operation, forge write or publication is authorized by this ADR.

## Dated correction, 2026-11-29

The 262-byte prefix claim above was false. ISO 9660 uses a deeper fixed-offset
check, and type/archive names provide separate skip routes. [ADR 0042](0042-close-text-scan-skip-paths.md)
amends the padding choice, scan-copy names and message ignore translation,
records the global worktree/history fingerprint effect and states the remaining
archive-member, Git-binary, empty-file and class (b) name limits. The earlier
wording is retained as the historical decision, not the current coverage claim.
