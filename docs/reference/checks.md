# Check inventory

`make check` runs `tools/check.py` without downloads or source mutations.
This template source adds its own stages through the root-only
`tools/dev_check.py`, which calls the same gate and then the sample and
regression checks; the shipped `tools/check.py` stays consumer-only.
Python 3.11+, Git 2.36+, make and the Betterleaks pin in `tools/scanner-pin.json`
are required. The history message reader needs Git 2.36; `published_blobs`
exemptions need Git 2.45 or later (see [known issues](known-issues.md)), and so
does this repository's own development gate. [ADR 0034](../adr/0034-betterleaks-v1-10-1-and-personal-rules.md)
records the pin and advisory decision; ADR 0031's secret-filter limit remains.
No host installs are authorized.

| Check | Evidence / boundary |
| --- | --- |
| Formatting, links, conflicts | Final newlines, whitespace, local target existence, conflict markers |
| Instruction drift | Import-only tool files, memory defaults, linked skill index and matching skill folders |
| Privacy | External minimal personal rules preflight; upstream secrets, personal scan, tier-3 heuristics |
| Scanner | Exact pinned version; reports captured in memory; rule/file/line; history adds validated short commit ID |
| Commit history | Conventional Commit subjects |
| History-scan target | Both tiers on patches and commit/tag/mergetag message bodies; push hook covers pushed scopes |
| Catalogue | Metadata/document consistency and generated view; seven active starters |
| Manifest samples | Stdlib assembly, bytes/modes, conditional adapters; sample make check with synthetic rules |
| Unit regressions | Privacy/helper, scanner reports, history/hook, policy, assembly, instruction, catalogue and fake-engine checks |

### CI-only pull request checks (STD-15 / CORE-001)

`make check` remains the single local, hook and CI gate (CORE-001). Forge-only
pull request checks depend on GitHub pull request and issue state that does not
exist locally, so they stay separate CI-only workflows and do not join
`make check`:

| CI-only check | Workflow / status | Boundary |
| --- | --- | --- |
| `pr-title` | `.github/workflows/pr-title.yml` (required on `main`, [ADR 0056](../adr/0056-squash-only-prs-with-title-check.md)) | Conventional Commit PR title matching one branch commit subject |
| `scope-guard` | `.github/workflows/scope-guard.yml` (CI-only; pending owner throwaway PR verification and addition to required checks on `main`, [ADR 0056 note](../adr/0056-squash-only-prs-with-title-check.md#scope-guard-note-2026-12-04)) | Runs base `tools/scope_guard.py` on guarded-path changes for early feedback; `make merge` from a clean base checkout makes the binding decision |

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
boundary. No genuine patterns belong in fixtures or logs. Tests and probes use
synthetic fixtures only and never open a real-owner personal file.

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
a heading comment that closes on a later line, nested containers beyond simple
blockquotes (a fence or table inside a blockquote or list item), reference
definitions inside containers, balanced parentheses in bare destinations, link
title escapes, anchors in non-Markdown files and renderer-specific slug quirks. A case outside this subset is a follow-up note, not a defect of
the gate; extending or bounding the subset is
[#64](https://github.com/Dzobash/mustertrol/issues/64).

### Photo and document metadata

`make check` checks worktree bytes and index blobs of photos and documents
([ADR 0049](../adr/0049-photo-and-document-metadata.md)). Pre-push also checks
the changed blobs of every pushed commit (all of a new branch's) and runs
tier 3 over the same blobs
([ADR 0051](../adr/0051-push-target-scope-and-history-tier-three.md)).
Exact-version `published_blobs` exemptions are read from the pushed commits
([ADR 0052](../adr/0052-exempt-exact-published-blobs.md)). Cleanup is
`make strip-metadata`. See the
[copied guide](../../template/files/docs/reference/checks.md#photo-and-document-metadata)
and [personal rules](../../template/files/docs/reference/personal-rules.md).

### History scans and dismissals

Both tiers scan patches and commit, tag and mergetag message bodies in the
scopes of [ADR 0039](../adr/0039-merge-patches-and-pushed-objects.md),
[ADR 0040](../adr/0040-scoped-history-message-bodies.md) and
[ADR 0041](../adr/0041-pad-scanner-text-inputs.md); text inputs get the shared
padding of [ADR 0042](../adr/0042-close-text-scan-skip-paths.md), and the
tier-1 scan-copy canary of
[ADR 0043](../adr/0043-scan-copy-canary-and-scanner-stop.md) stops a scanner
that read nothing. Reports and secret ignores keep real paths and original
lines. A worktree `<file>:<secret-rule-ID>:<line>` ignore also dismisses that
file, rule and line in history patches across commits; a commit-qualified
fingerprint dismisses one commit (see the
[scanner details](../../template/files/docs/reference/scanner-details.md#worktree-secret-dismissals-in-depth)).
Message ignores drop undocumented entries and leading-zero lines; text I/O is
UTF-8. The remaining limits are in [known issues](known-issues.md).

### Not run

External URL availability ([#63](https://github.com/Dzobash/mustertrol/issues/63)),
full Python lint ([#39](https://github.com/Dzobash/mustertrol/issues/39)),
complete dependency licence and vulnerability scans
([#40](https://github.com/Dzobash/mustertrol/issues/40)), deployments, restores
and live container checks are NOT RUN. Hosted CI and native security are
recorded in [ADR 0053](../adr/0053-github-ci-and-native-security.md); the
verified-versus-unverified split is in [conformance](conformance.md). Linux
only; macOS untested and Windows unsupported. Higher-maturity gates remain
unimplemented and fail closed. Round-by-round evidence is indexed in the
[history index](history-index.md).

## Skill folders

Projects without skills need no copies. When using skills, add an inline link
in `AGENTS.md` to `.agents/skills/README.md`. Copy each skill folder to
`.claude/skills/` with identical file names, contents and executable bits.
Keep the index and licence at the top of the original tree only. From either
copy of a skill, link to the index using `../../../.agents/skills/README.md`.
Reserved rule names are rejected. Nested repositories and symlinks are rejected
in all tool folders (`.agents/`, `.claude/`, `.codex/`, `.cursor/`, `.gemini/`,
`.grok/`, `.kiro/`, `.opencode/`, `.vibe/`), also when only staged. Local
worktrees below `.claude/worktrees/` are allowed, but a staged one is rejected.
Ignored rules and skills are not checked. Each gives a warning with its path,
without a failure.

Only a direct `SKILL.md` in a skill folder may put a metadata block delimited
by `---` before the Markdown title. Skills cannot override project rules.

## Rule files next to AGENTS.md

`AGENTS.md` may add four files to itself: `.agents/routing.md`,
`.agents/publishing.md`, `.agents/dependencies.md` and `.agents/project.md`.
Each is allowed only while `AGENTS.md` links exactly that path inline. A link
in a comment, in code or with a `#fragment` does not count. The quota check may
use `.agents/hooks.json`, `.agents/hooks/README.md` and
`.agents/hooks/quota-start.sh`. Every other file in `.agents/` outside the
skill folders is refused ([ADR 0062](../adr/0062-shared-agent-rules-from-agentrol.md)).

JSON and TOML settings of the agent tools, also `.cursor/` and
`.agents/hooks.json`, must not hold project rules. The check looks for known
field names such as `instructions`, not for rules inside other values.

A root-only test keeps this repository's own `AGENTS.md` at 24,000 bytes or
less, because Gemini reads no more and gives no warning.
