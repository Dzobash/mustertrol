# 0042: Close remaining text-scan skip paths

Status: Accepted (owner's round-2p brief, 2026-11-29)
Amends: 0041

## Context and sources

This amends [ADR 0041](0041-pad-scanner-text-inputs.md). Its claim of a
262-byte signature prefix was false: Betterleaks v1.10.1 passes its first read,
up to 100,000 bytes, to `filetype.Match`, rather than a fixed short prefix.
The [file source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/sources/file.go)
checks the application MIME type in `fileFragments`. The
[ISO matcher](https://raw.githubusercontent.com/h2non/filetype/v1.1.3/matchers/archive.go)
(`Iso`, lines 173–178 in the literal source read for this round) checks
`CD001` at zero-based bytes 32769–32773 without a byte-zero signature.
A 512-byte padding line can therefore turn valid text into a skipped input.

Names cause a separate skip. The upstream
[default prefilter](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/config/betterleaks.toml)
(lines 25–49) skips matching paths and can prune a directory's subtree.
The file source's archive route (lines 141–161) also identifies by name;
`.tar` has a separate content-aware branch. Betterleaks
[pins](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/go.mod)
`mholt/archives` at `ef71b7a32fae`. Its
[Identify](https://raw.githubusercontent.com/mholt/archives/ef71b7a32fae/formats.go)
uses only the base name (line 45), and
[Tar.Match](https://raw.githubusercontent.com/mholt/archives/ef71b7a32fae/tar.go)
recognizes a `tar` dot-component (lines 53–63).
These sources were read afresh; no fetched code was executed or installed.

## Decision: one ISO-safe padding choice

Use `scanner.padding_line()` for message bodies and Git-text worktree copies.
The usual line is 511 spaces plus a newline, 512 bytes. If original bytes
32257–32261 equal `CD001`, use 512 spaces plus a newline, 513 bytes. This shifts
the ISO signature out of its fixed window. Both forms remain exactly one line,
so existing report subtraction and original-line ignore translation stay valid.
Adjacent offsets keep the normal line. Git-text still means no NUL in the first
8,000 bytes; message UTF-8, encoding-header, NUL and size checks remain.

## Decision: separate type-name rules from other name rules

Class (a) claims a binary, media, document or archive type. For Git-text files,
neutralize only matching components in the private scan copy. Each replacement
is `scan-input-` plus 24 random hexadecimal characters: dotless, containing no
part of the real name, checked against real scanned paths and prior replacements.
It occupies the same parent directory in the scan copy, except where a parent
component must itself be neutralized. Repository paths and bytes are not changed.

| Class (a) | Upstream source |
| --- | --- |
| Images: bmp, gif, jpg, jpeg, png, svg, tif, tiff | Default prefilter line 26 |
| Fonts: eot, otf, ttf, woff, woff2 (`[ot]tf`) | Line 27 |
| doc, docx, xls, xlsx, pdf, bin, socket, vsidx, v2, suo, wsuo, dll, pdb, exe, gltf | Line 28 |
| gem | Line 46 |
| Archive base names: zip, gz, tgz, bz2, xz, zst, lz4, lz, rar, 7z, br, sz, s2, zz, mz; any `tar` dot-component | File archive route and pinned archive matchers |

The extra archive suffixes are documented in
[MinLZ.Extension](https://raw.githubusercontent.com/mholt/archives/ef71b7a32fae/minlz.go)
(line 23, `.mz`) and
[Sz.Match](https://raw.githubusercontent.com/mholt/archives/ef71b7a32fae/sz.go)
(lines 55–56, `.sz` and `.s2`). They supplement the brief's examples.
Type-named directories such as `images.png/` also need neutral names.
Archive-named directories such as `pack.zip/notes.md` trigger neither route:
the archive test uses the file's base name, so those directory names stay.

Class (b) keeps upstream behavior unchanged. These are the other prefilter rules,
with their exact regex scope retained, rather than all files in these categories:

| Class (b), still skipped when matched | Default prefilter lines |
| --- | --- |
| gitleaks.toml | 25 |
| go.mod, go.sum, go.work, go.work.sum | 29 |
| vendor/modules.txt and the listed vendored Go trees; vendor/bundle, vendor/ruby | 30–31, 45 |
| gradlew, gradlew.bat, gradle.lockfile, mvnw, mvnw.cmd, .mvn wrapper downloader | 32–35 |
| node_modules; JS lock files; bower_components | 36–38 |
| Listed vendored JS names and maps; javascript.json | 39–40 |
| Pipfile.lock, poetry.lock; env/venv/virtualenv library trees; Python library trees; dist-info | 41–44 |
| verification-metadata.xml, Database.refactorlog, .git | 47–49 |

Findings map neutral names back to original paths and subtract the padding line.
Worktree secret ignores keep naming the real path and original line; translation
maps them to the private neutral path when necessary. Tier 2 receives no secret
ignore path. Upstream rules, scanner version and class (b) skips are unchanged.

## Ignore boundaries and error handling

The message translator now drops entries outside its documented commit, tag and
mergetag aliases and accepts positive decimal lines without leading zeros only.
It uses strict UTF-8; all message adapter text `os.fdopen` calls name that encoding.
It checks `fstat` before creating a text reader, closes rejected descriptors and
refuses symlinks, FIFOs, directories and undecodable input. FIFO probes have their
own timeout, so a removed guard fails a test instead of hanging the full suite.
The Git batch reader guards kill and stream closure, reaches `wait()` and retains
an earlier refusal and the patch/message failure summary.

A worktree ignore `<file>:<secret-rule-ID>:<line>` also matches the same file,
rule and line in history patches, across commits: upstream's
[global fingerprint](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/detect/detect.go)
(`Detector.ignore`, lines 647–663) is checked before its commit fingerprint.
Use a commit-qualified history fingerprint to dismiss only a reviewed commit.
A suppression never removes data or makes a real secret safe. Personal findings
remain non-dismissible. This global behavior is documented, not changed.

## Remaining limits, options and exit

A small real archive with no NUL in its first 8,000 bytes is scanned as text
and is not unpacked, so its members are not scanned as separate files. An
archive that Git treats as binary can still be unpacked by upstream; a member
can still hit the application-type skip. (Corrected 2026-11-29. The previous
sentence said members of real archives are scanned unpadded by upstream, for
example `real.zip!inner.txt`.) Files Git treats as binary keep their original
names, bytes and upstream handling, including possible skips. Upstream skips empty files; an empty message is valid input.
Class (b) rules still skip matching names. The accepted secret-filter limitation,
Git identity/header exclusions, notes-ref scope and unsupported-platform limits
remain. A pass is not proof of absence of sensitive data.

1. Chosen: adjust private padding and class (a) names, retaining original reports
   and dismissals. No new dependency or service cost; copies, randomness and mapping
   add local work. Exit requires an adapter review and real-binary compatibility
   checks when the pin or upstream matchers change.
2. Rebuild/replace the scanner or change its upstream rules. Greater maintenance,
   trust and migration cost; outside this confirmed round.
3. Keep fixed padding and real type names. Less mapping code but preserves the
   reproduced false passes; rejected by the owner.

[Round-2p validation](../reference/round-2p-validation.md) distinguishes rerun and
relayed evidence. Container approvals, Proposed licences and publication
boundaries remain unchanged; local tests authorize no deployment or publication.

## Dated note (2026-11-29, round 2q)

The decision is unchanged. Two sentences were corrected. The ISO matcher
citation now says lines 173–178; it previously said 173–177. The remaining-limits
paragraph now says a small real archive with no NUL in its first 8,000 bytes is
scanned as text and is not unpacked. [ADR 0043](0043-scan-copy-canary-and-scanner-stop.md)
adds the scan-copy canary and the stop on further scanner work.
