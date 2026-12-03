# Check inventory

`make check` runs `tools/check.py` without downloads or source mutations.
This template source adds its own stages through the root-only
`tools/dev_check.py`, which calls the same gate and then the sample and
regression checks; the shipped `tools/check.py` stays consumer-only.
Python 3.11+, Git 2.36+, make and the Betterleaks pin in `tools/scanner-pin.json`
are required. [ADR 0034](../adr/0034-betterleaks-v1-10-1-and-personal-rules.md)
records the pin and advisory decision; ADR 0031's secret-filter limit remains.
No host installs are authorized.

| Check | Evidence / boundary |
| --- | --- |
| Formatting, links, conflicts | Final newlines, whitespace, local target existence, conflict markers |
| Instruction drift | Import-only tool files, memory defaults |
| Privacy | External minimal personal rules preflight; upstream secrets, personal scan, tier-3 heuristics |
| Scanner | Exact pinned version; reports captured in memory; rule/file/line; history adds validated short commit ID |
| Commit history | Conventional Commit subjects |
| History-scan target | Both tiers on patches and commit/tag/mergetag message bodies; push hook covers pushed scopes |
| Catalogue | Metadata/document consistency and generated view; seven active starters |
| Manifest samples | Stdlib assembly, bytes/modes, conditional adapters; sample make check with synthetic rules |
| Unit regressions | Privacy/helper, scanner reports, history/hook, policy, assembly, instruction, catalogue and fake-engine checks |

Missing external rules stop the gate before scanners and downstream checks;
missing/mismatched scanners are NOT RUN and failure. Empty rules warn each
run and name `make privacy-init` as the remedy. The helper offers values or a
confirmed blank file, and keep/add or start-new choices for existing rules; see
[ADR 0038](../adr/0038-explicit-helper-rule-choices.md). Separate unit and
scanner-double results must be labelled; they do not prove real detection. Tests and sample assembly never run the interactive
helper: they supply synthetic fixtures directly. Helper tests simulate a user
with synthetic candidates and a temporary home.

Use `make test` for separate offline tests. If the temporary folder lies in
Git, select a disposable TMPDIR outside every repository; do not weaken the
boundary. No genuine patterns belong in fixtures or logs. Every real run in
round 2i is confined to the single authorized scratch download and synthetic
fixtures. No real-owner personal file is accessed.

The [copied scanner details](../../template/files/docs/reference/scanner-details.md) explain
helper use, history scope, scanner setup and limitations. Both tiers keep
Git configuration isolation enabled; commands never include
`--trust-local-git-config`. A report is sent to stdout and captured, never a
disk file. Raw diagnostics and source lines are withheld even on failure.

The offline gate checks Markdown structure without a network. A local link to
an existing file must resolve. A `#fragment` (alone, or after a Markdown file in
the repository) must match a heading slug built by GitHub's section-link rules
(lower case, punctuation dropped, HTML entities decoded, spaces to hyphens,
`-N` for repeats), a setext heading, `#top` or an HTML `id`/`name`. A line that
starts with a pipe must belong to a table whose header and delimiter rows have
the same number of columns.

### Supported Markdown subset

This is a small offline checker, not a CommonMark parser. It holds two
invariants everywhere and models:

- **Invariant A, nothing is deleted.** Every step that excludes text (fenced
  code, code spans, HTML comments) replaces the excluded characters with spaces
  of equal length and keeps the newlines, so no step can join the text on both
  sides into a link, and line numbers and columns hold. A destination, and the
  character right after it, must not touch blanked text, and a definition's
  indent and the gap before its destination must be real whitespace: a
  destination cut short by a code span or comment is not read as a link (so a
  destination that itself holds a code span is not checked). A line that begins
  with an HTML comment starts an HTML block, so it is no heading, setext
  underline or table row. A heading's text is rendered text: a comment that
  opens and closes on the heading's own line is removed when its slug is made.
  A comment that starts in a heading and closes on a later line is not modelled;
- **Invariant B, escapes before terminators.** Every destination form
  (inline bare, inline `<...>`, reference bare, reference `<...>`) consumes a
  backslash escape (`\)`, `\>`, `\]`, `\\` and the other ASCII punctuation)
  before it looks for a terminator, and decodes it before the target is
  resolved and compared. A backslash before anything else is a plain character.
  A bare destination ends at whitespace, and an inline one also at the first
  unescaped `)`; an `<...>` destination may hold spaces and `)`;
- inline links and reference definitions as link sources; a backslash-escaped
  `[`, `]`, `(` or `)` is text, not link syntax;
- fenced code (backticks or tildes), code spans and HTML comments, read in one
  left-to-right pass in document order, so none of them counts as a link or an
  anchor; a `<!--` inside a code span or after a backslash is text and opens no
  comment. Here a code span is one that opens and closes on the same line; a
  span that runs over several lines is not recognised when a comment starts;
- ATX headings, also behind blockquote markers and one list-item marker, and
  simple setext headings (one paragraph line above `===` or `---`);
- tables ended by a blank line, a fence, a thematic break (`---`, `***`, `___`)
  or another block start.

Not modelled, so a pass is not proof of a working anchor on every renderer:
indented code blocks, links inside HTML blocks, multi-line setext headings,
a heading comment that closes on a later line, nested containers beyond simple blockquotes (a fence or table inside a
blockquote or list item), anchors in non-Markdown files and renderer-specific
slug quirks. A case outside this subset is a follow-up note, not a defect of
the gate.

External URL availability, full Python lint, complete dependency licence and
vulnerability scans, real forge CI/enforcement, deployments/restores and live
container checks remain NOT RUN. Linux only; macOS untested and Windows
unsupported. Higher-maturity gates remain unimplemented and fail closed.
See [round-2i evidence](round-2i-validation.md) for executed synthetic checks.

[Round-2j review-fix evidence](round-2j-validation.md) records the current helper
and ignore-file behavior; the round-2i page is historical evidence.

[Round-2k direct-history evidence](round-2k-validation.md) records the current
ignore-entry policy and shared pre-push history routine.

[Round-2l helper-choice evidence](round-2l-validation.md) records the explicit
blank/keep/start-new choices, remedy warning and N1–N3 regressions. It includes
the dated correction to round 2k's C1 removal-check claim.

[Round-2m history-gap evidence](round-2m-validation.md) records red-test commits,
merge and pushed-object fixes, real-binary probes and fixed-file copy inventories.
[ADR 0039](../adr/0039-merge-patches-and-pushed-objects.md) records the chosen
ranges, Git minimum and duplicate/performance costs. That page is historical:
round 2n adds message bodies. Git identity fields remain outside scope; see the
[remaining limits](known-issues.md#s2-git-identities-and-remaining-message-limits).

[Round-2n evidence](round-2n-validation.md) records Q1–Q5, P1–P3, scoped message
coverage, secret-only dismissals and the copy inventories for existing projects.
[ADR 0040](../adr/0040-scoped-history-message-bodies.md) amends ADR 0039's message
limit and bounded creation scopes.

[Round-2o evidence](round-2o-validation.md) records text padding, original-line
worktree/message dismissals, encoding refusals, mergetag messages and fixed-file
inventories since rounds 2k through 2n. [ADR 0041](../adr/0041-pad-scanner-text-inputs.md)
amends ADR 0040; Git 2.36 is now required by the message batch reader. Notes refs
are scanned as patches on manual/creation scans and notes-ref updates, not added
by branch-only updates. Other non-identity headers remain out of scope. Worktree
files with a NUL in their first 8,000 bytes retain upstream's handling and skips.

[Round-2p evidence](round-2p-validation.md) supersedes round 2o's fixed-prefix
claim. [ADR 0042](../adr/0042-close-text-scan-skip-paths.md) records the shared
512/513-byte ISO-safe padding choice, class (a) type/archive names neutralized in
Git-text scan copies and class (b) name rules left unchanged. Reports and secret
ignores retain real paths and original lines. A small real archive with no NUL
in its first 8,000 bytes is scanned as text and not unpacked. Git-binary files
retain upstream handling, empty files are skipped, and matching class (b) names
still skip inputs. History name skips, unanchored path rules and the scan-copy
NOT RUN are in [known issues](known-issues.md#s4-history-names-small-archives-path-substrings-and-tmpdir)
and [ADR 0043](../adr/0043-scan-copy-canary-and-scanner-stop.md).

A worktree `<file>:<secret-rule-ID>:<line>` ignore also dismisses the same rule
and line of that file in history patches, across commits, through upstream's
global fingerprint. Use a commit-qualified history fingerprint when only one
reviewed commit should be dismissed. The copied guide gives an example. Message
ignores now drop undocumented entries and leading-zero lines; text I/O is
explicit UTF-8. Directory ignore inputs are checked with `fstat` before reading,
and FIFO regression probes have independent deadlines.

[Round-2s evidence](round-2s-validation.md) records the fixed-file version
guard, tailored pins and ignore rules, sample logging and current gate results.

[Round-2t evidence](round-2t-validation.md) records metadata wiring, embedded
image tests and safe cleanup. The round-2t-fix gate checks worktree bytes and
index blobs through `make check`; pre-push also checks changed blobs of
every pushed commit (all of a new branch's), and runs tier 3 over the same blobs
([ADR 0051](../adr/0051-push-target-scope-and-history-tier-three.md)). The original round-2t-v1 hook claim covered worktree bytes
only and missed dirty staged/pushed versions. Visible document text and
historical metadata outside the push scopes remain outside this metadata check.
See the [copied guide](../../template/files/docs/reference/checks.md#photo-and-document-metadata)
and [personal rules](../../template/files/docs/reference/personal-rules.md).
