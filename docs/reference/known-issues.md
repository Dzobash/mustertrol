# Known issues

## G1: Unpinned images outside FROM (medium, deferred)

The round-2d peer review of `469960690bca030a286db57e80abf96ee9047e1c`
by Claude Fable 5.2 (Anthropic), dated 2026-11-09, found that the runner's
`pinned_bases()` check accepts image references outside ordinary FROM lines:

- `COPY --from=docker.io/library/debian:latest …`
- `RUN --mount=type=bind,from=debian:latest,…`
- A heredoc end marker ending with a backslash can make the line parser swallow
  a following `FROM debian:latest`.

These are parser acceptance findings. The reviewer did not run an engine to
prove a resulting image pull. Fix direction: check every `from=` value like
FROM (an earlier stage or a digest-pinned image), and refuse heredocs as
unsupported grammar, just as parser directives are refused. Add regression
checks that fail without those fixes. G2 also notes an untested redundant base
check in transaction(); G3 notes Git boundaries around temporary privacy files.

Owner decision 2026-11-09: **G1 is not fixed in round 2e.** No runner code or
container recipe is changed. The [container approval gate in AGENTS.md](../../AGENTS.md#container-boundary-round-2c)
**stays open**: each pull, each build and each run still needs explicit owner
approval, naming image and purpose. Only the owner may close it in writing
after the stated fixes and clean exact-commit review. Fake-engine tests do not
close it. No container operation was performed in round 2e. The runner is a
mustertrol development tool, not a v1 consumer module or creation prerequisite.

## Template checkpoint limits

- Mustertrol is MIT per [ADR 0015](../adr/0015-licence.md), with private
  reporting per [ADR 0019](../adr/0019-security-contact.md). Enabling that
  setting is NOT RUN. Identity remains Proposed. Publication still needs the
  owner's explicit authorization; none is given here.
- Fixed files, answer policy and stdlib assembly tests exist. Language setup
  and structured-logging instrumentation still need user-specific choices and
  execution. The two limited kickoff trials are recorded below. Logging is
  not applicable when nothing runs, for any profile.
- Round 2i's development-gate NOT RUN result is historical. Round 2s runs the
  gate with the reused real binary and blank synthetic personal rules; fixture
  probes use synthetic values. Blank rules check no real identity. See
  [round-2s validation](round-2s-validation.md); no owner's rules or data were used.
- Tier-3 detection is heuristic; URLs, single-label hosts and encoded data need
  human review. Unfilled external starter patterns warn and protect no real identity.
- Full dependency vulnerability/licence scans, real-owner history, external link
  availability and Python style checks remain NOT RUN. Local Markdown anchors and
  tables are checked offline; the limits are in [checks](checks.md).
- A standard-library example, introductory README and
  [update guide](../../UPDATING.md) now ship. The guide's
  [ADR 0044](../adr/0044-reviewed-template-updates.md) is Accepted.
  Fixed stacks, forge files and the consumer container module remain deferred.
  The example language check is separate from the synthetic scanner evidence.
  Hosted CI/native security,
  live enforcement, deployment, restore and cross-platform behavior are NOT RUN.
- Fixed imports cover the existing Claude/Gemini adapters only. Other tools and
  memory opt-in need current documentation and separately reviewed adapters;
  tool files alone never enforce data permissions or command boundaries.
- Older template versions were reused across commits with different fixed
  files; their version alone cannot identify the source. From `round-2s-v1`,
  [ADR 0045](../adr/0045-template-version-scheme.md) requires a version bump
  for every fixed-file or selection change, guarded by a development-only
  digest lock. Tags mark releases once published; no release tags exist yet.
  New Git-based copies record `template_commit`; older or non-Git copies
  still need UPDATING §1's candidate comparisons before a file can be called
  locally edited. No real update trial has tested the guide. G1 and its
  container approval gate remain open.

Fixes need reproducing checks. Upstream workarounds require a tested ADR
exception with owner role and removal condition. Never weaken a refusal to
turn an unavailable check into a pass.

## Round 2s: F1–F4, D1–D5, T2-2 and T2-3 fixed

Version `round-2s-v1` closes these template findings, not the separate
container findings with the same F labels. [Validation](round-2s-validation.md)
records the suite, real-scanner gate and fixed-file inventory.

| Finding | Resolution |
| --- | --- |
| F1 | Additional catalogue standards may be activated by user ADR; the seven starters stay required |
| F2 / D5 | `mise.toml` is tailored to project pins; the scanner pin stays fixed |
| F3 | Copied instructions and review standard agree with kickoff: amend only a local commit neither reviewed nor pushed; trailer names the model |
| F4 | Full flat logging rules stay in STD-01; copied AGENTS.md has a short linked rule |
| D1 | Update guide compares executable modes with `git ls-tree` |
| D2 | Full interview includes K1, K4 and K5 and the licence/contact recommendation |
| D3 | Runtime samples emit flat STD-01 records; nesting regression added |
| D4 | Accepted ADR 0044 records `template_commit` and the candidate-commit rule |
| T2-2 | `.gitignore` is tailored; the gate requires all six lines and refuses later negations of them |
| T2-3 | Missing dependencies fail as NOT RUN unless the user accepts an ADR; install help distinguishes project-local approval from user-run system installs |

## Round 2s fix follow-up: round-2s-v2

Version `round-2s-v2` fixes the review gaps in nested ignore checks, Git line
parsing, version-lock starter coverage/history and D3 regression coverage.
Since `5020f22`, fixed targets `AGENTS.md`, `docs/reference/checks.md`,
`standards/32-dependency-trust.md` and `tools/check.py` change; no modes change.
The tailored `.gitignore` starter adds safe env defaults. Install-route,
update, licence and pin-source wording is aligned. The suite passes 290 tests
(28 skipped without the real scanner; 3 skipped with it). The real-scanner
`make check` also passes 290 tests (3 skipped).
See [fix validation](round-2s-validation.md#round-2s-v2-fixes-2026-11-29).
T2-4 and T2-5 remain open. Delta review found the follow-ups below.

## Round 2s second code fix: round-2s-v3

The second code fix covers every `.gitignore` Git reads, even ignored files
in visible directories, while skipping ignored directories. It corrects
bracketed slash and unclosed POSIX-class parsing, refuses NUL bytes with the
file name, and tests invalid version history directly through `check()`.
Since `b331448`, only fixed target `tools/check.py` changes; no modes change.
The STD-32 wording follow-up is assigned to a separate builder; the combined
tree needs a refreshed version lock and review.
The suite passes 293 tests (28 skipped without real-scanner opt-in; 3 skipped
with it). Real-binary `make check` passes, including 293 tests (3 skipped).
See [second code-fix validation](round-2s-validation.md#round-2s-v3-code-fixes-2026-11-29).
T2-4 and T2-5 remain open; independent delta review is pending.

## Round 2s combined fix: round-2s-v4

The coordinator merged the second code fix (`round-2s-v3`) with the STD-32
wording fix: never use, run or offer a never-list route; agents never run
global or sudo host installs. The combined tree is `round-2s-v4`. See
[combined validation](round-2s-validation.md#round-2s-v4-combined-fixes-2026-11-29).

## Round 2t: Metadata coverage limits

[ADR 0049](../adr/0049-photo-and-document-metadata.md) adds photo/document
metadata checks and approved cleanup, with exact-path ADR exemptions. See
[validation](round-2t-validation.md) and [user help](../../template/files/docs/reference/checks.md#photo-and-document-metadata).
Worktree and index metadata are checked; pre-push adds changed blobs of every
pushed commit, all of a new branch's ([ADR 0051](../adr/0051-push-target-scope-and-history-tier-three.md)). Limits:

- Visible document text, plain ZIP contents, SVG data-URI images and video/audio
  are not checked.
- Metadata in commits an updated branch already had is not checked again;
  cleaning it needs an owner-approved history rewrite.
- Old binary Office formats and unsupported photos fail; convert them first.
- PDF cleanup is not offered; export a clean copy from your PDF program.
- Non-standard PDF Info keys (for example `/Company`) are not read by the check.
- Inline images in PDFs are not checked; scanned-image streams in PDFs give a WARN.
- T2-4 and T2-5 remain open. For interrupted helper saves, see
  [personal rules](../../template/files/docs/reference/personal-rules.md).

Low findings from both round-2t reviews and both delta reviews, in one list:

- Duplicate ZIP entries and ZIP expansion memory/time costs; very large
  `document.xml` parts.
- Clean ASCII PDFs can fail the generic text-formatting check.
- Document part names and PDF Info-key names can appear in the place field.
- Comments in PDF dictionaries; a `/T(` flood that is slow; `#xx` escapes are not decoded in
  `/Encrypt`, `/Prev`, `/XRef` and `/Filter`, and decoding inside strings can turn a path
  finding into a WARN.
- Inflate end-of-stream, predictor and ratio edge cases, including predictor
  object streams; stream keyword boundaries.
- XMP prefix variants, strict OOXML namespaces, PNG `caBX` (C2PA) chunks.
- GIF trailing bytes; a big-endian orientation-only Exif segment always fails.
- Backup chmod ordering; the ADR status regex matches any line.
- Ctrl-C held during a helper save is dropped rather than re-delivered.
- The `privacy.md` link wording needs a documentation follow-up.

Final-check findings (round 2t, `1d198c8`); open unless marked fixed:

- Fixed in round-2t-v7 (was Medium): a clean PDF form whose page and widget share one
  object stream failed as "PDF annotation /T"; subtypes now count only after `/Subtype`.
- Fixed in round-2t-v7 (was Medium): an external `.rels` path written as `C:/…` passed;
  drive letters now take either slash.
- Low (since round-2t-v8): an annotation whose `/Subtype` is an indirect reference or
  an unlisted name is reported only when its object (or its object-stream member)
  holds a literal `/Annot` token and no `/Widget`; a page's `/Annots` list does not count.
  Object-stream members are judged one at a time when the member table is plausible
  (first offset 0; in every member, dictionaries open and close in order outside
  strings and comments); otherwise the stream is judged whole.
- Fixed in round-2t-v28: the pre-push hook passes `--pre-push` to the gate.
  Staged checks in `make check` and the commit hook no longer depend on an environment setting.
- Fixed in round-2t-v5: a new branch trusted commits any
  remote-tracking ref already had; it now skips only what the push target advertises.
- Low: a clean `/DCTDecode` JPEG with an indirect `/Length` can fail as data after the end
  marker; WARN-only pushed files still print a fix line; `TargetMode` was matched
  case-sensitively (fixed in round-2t-v7); raw U+FEFF literals in source were
  replaced with escapes in round-2t-v28.

## Round 2t review 3: push-history gaps (round-2t-v5)

An outside review (Sol, review round 3) and the owner found four gaps; eight
independent verifiers reproduced them on `0c4975e`. Fixed in round-2t-v5 per
[ADR 0051](../adr/0051-push-target-scope-and-history-tier-three.md):

- Major: tier 3 read only current files, so a value removed by a later commit
  was still pushed. Pre-push now runs tier 3 over pushed blobs.
- Low (rated Major by the review): a new branch skipped commits on any remote,
  so a private backup could exempt a public first push. Only the target counts now.
- Minor: the pushed-blob fix line suggested "amend or add a commit"; a cleanup
  commit never clears it. The line now names the commit to rewrite.
- Minor: an Inkscape PNG failed tier 3 with no remedy. Metadata now runs first
  and tier 3 points media files to `make strip-metadata`.

Five independent reviews of `b7703e3` (Sol, GLM, Opus, DeepSeek, Mistral) led to
round-2t-v6: trust needs the push URL to equal the remote's only fetch URL, nested
remote names are refused, every commit adding a flagged version is named, finding
lines escape file names, and `tier3_files` must be a list.

A council (Opus, Mistral Large; Sol preferred scanning every commit) first chose
to ask the push target with `git ls-remote` before skipping commits, because a
remote moved with `git remote set-url` kept trusted private tracking refs. Six
review rounds then found further ways around that query (URL rewriting, askpass,
transport settings, remote helpers, a shallow target advertising a tip whose
history it lacks). The council reconsidered (Opus and Sol for checking every
commit) and a new branch now has every pushed commit checked, with no query.

Remaining limits: commit and tag messages get no tier-3 scan; old findings
already on the target block a new branch until an owner-approved rewrite, an
exact-path exemption, or an exact-version `published_blobs` exemption
([ADR 0052](../adr/0052-exempt-exact-published-blobs.md), round-2t-v22); a
project's first push may flag tier-3 values in old history.

Version note: the push-history branch (`e5c6fcf`) and the metadata branch
(`0bbe7a5`) both used `round-2t-v7` for different contents; `round-2t-v8` is the
metadata branch alone and `round-2t-v9` is their merge. `round-2t-v10` is the
push-history branch's next fix, `round-2t-v11` the metadata branch's, and
`round-2t-v12` merges them; `round-2t-v13` is the push-history branch's next fix
and `round-2t-v14` the metadata branch's; `round-2t-v15` merges them;
`round-2t-v16` is the push-history branch's next fix and `round-2t-v17` the metadata
branch's; `round-2t-v18` is the push-history branch's and `round-2t-v19` the
metadata branch's after that; `round-2t-v20` (push-history: check every commit of a
new branch) and `round-2t-v19` merge as `round-2t-v21`.
`round-2t-v22` adds exact-version `published_blobs` exemptions (ADR 0052);
`round-2t-v23` reads their ADR status and table rows outside fenced code;
`round-2t-v24` replaces that with the ADR's fixed header and reads the policy
from the pushed commits; `round-2t-v25` accepts only regular files there, splits
the header on real newlines and never fetches lazily; `round-2t-v26` refuses a
lone CR in the header and applies no exemption on Git before 2.45 or when
`git version` fails (`round-2t-v27`). The older `metadata_files` and `tier3_files` ADR
checks still search the whole ADR for an accepted status and read the working
tree; tightening them the same way is open.

## T2-4: Copied file and documentation volume (open)

The volume remains an open usability concern. Shortening the logging summary
does not close it. No new kickoff trial has assessed the round-2s file set;
the earlier trial does not establish that its volume is suitable for users.

## T2-5: Conservative ignore-negation check

The required-ignore check compares a negation's last path component with the
protected names. It does not model every parent-directory exclusion or
file-versus-directory distinction. Some harmless path-scoped exceptions are
therefore refused. For example, `docs/` followed by `!docs/.env` cannot
reopen the child in Git while its parent stays ignored, but the check still
rejects that negation. Remove the ineffective exception and rerun the check;
keep all six required lines. Do not weaken the gate or re-include real env
files to get a pass. Use a safely named sample such as `.env.example` for
documentation: `!docs/.env.example` is accepted by the current checker.
This corrects the earlier reported example, which did not reproduce.
Broader exception support needs a separately reviewed change.

## Kickoff trial 1: K1–K5 fixed

On 2026-11-29, the coordinator played a new user while Gemini 4 Neon and
Mistral Large 4 created repositories from `round-2q-v1` (`efcd530`). Their
first passing `make check` took about 10 and 8 minutes respectively. Both
`make history-scan` runs passed. The coordinator compared fixed files: bytes
and modes matched, 33/33 for Gemini and 32/32 for Mistral.

The trial used a blank synthetic personal-rules file supplied by the
coordinator. It did not test `make privacy-init` with a real user or establish
protection of real personal data. It also did not test scanner downloads,
forges, remote pushes, the full interview, strict/full-auto autonomy,
Claude adapters, third-party application dependencies or macOS.

Round 2r fixes the five wording findings in [KICKOFF](../../KICKOFF.md):

- K1: an unanswered scanner route is an explicit open question; the AI never
  supplies it silently.
- K2: the commit trailer names the model, with a placeholder example.
- K3: amend is limited to local commits neither pushed nor reviewed; a fix
  after either event is a new commit and needs a new review.
- K4: open questions come first, with one line per plan item; maintenance
  evidence goes in ADRs.
- K5: open questions use plain text that allows a free answer.

These are documentation fixes. A repeat kickoff trial of `round-2r-v1` has
not run; the older trial does not prove the new wording prevents recurrence.

## S1: Betterleaks v1 secret-filter limit (accepted)

The unchanged upstream filter can miss secrets containing `false`, starting
with `true`, or ending with `null`, regardless of case. The owner accepted
option 2 on 2026-11-10: use upstream secret rules as shipped. ADR 0034 moves
the pin to v1.10.1 and adds a separate personal-rules run, without inheriting
this filter. It authorizes no corrected secret filter, rebuild, alternative
scanner or v2 candidate. The alternative inspected scanner
has the same defect. A pass is not proof that no secret exists. See
[ADR 0031](../adr/0031-betterleaks-new-maintenance-flag.md) for sources, reasons
and the three accepted dependency-version alerts. Re-check on every update,
a stable release containing upstream fix 415, or v2 becoming stable.

## Round-2i privacy limits

The user alone runs the helper. Empty rules still detect no personal data;
legacy literal files must be explicitly converted. Matching is case-insensitive
with ASCII word boundaries, so substrings embedded in larger word tokens are
intentionally not covered. Binary/encoded/archive behavior belongs to the
pinned scanner; the old raw-byte literal matcher no longer runs. Memory-only
scanner reports can contain sensitive data internally, but only rule ID, file
and line are emitted; history adds a validated short hexadecimal commit ID. An
upstream execution error stops the check, never passes it. Personal scans reject
ignore entries naming personal rules, while leaving secret entries alone; ignore-file contents are scanned. History scans the
repository directly so upload-pack filtering and other worktree HEADs cannot
be lost through a mirror. Inline allow comments cannot suppress personal
findings. See [ADR 0037](../adr/0037-direct-personal-history-and-ignore-entries.md).

History scans cover all reachable local refs and require complete history.
The push hook scans every non-deletion ref: all local refs plus pushed IDs when
any ref is new, otherwise each line's new commits. Unreachable objects not
explicitly pushed and reflogs are outside the claim. Message bodies are covered
by ADR 0040; Git identity fields are not. Scheduled
scans remain the user's choice. See
[ADR 0039](../adr/0039-merge-patches-and-pushed-objects.md).
The Git textconv advisory affects versions before v1.10.0 and is patched in
v1.10.0. The owner accepted continuation to v1.10.1; no scanner command may
pass `--trust-local-git-config`. See
[ADR 0034](../adr/0034-betterleaks-v1-10-1-and-personal-rules.md) for sources.

## Worktree secret fingerprints

Round 2o supports reviewed worktree false positives through repository-relative
`<file>:<secret-rule-ID>:<original-line>` entries, as well as upstream inline allow
comments. Secret entries use exact paths without `./` and positive decimal lines
without leading zeros. Private generated ignores map these entries to scan-copy
paths and shifted lines. The repository ignore file is never rewritten. Wrong
file/rule/line entries do not dismiss findings. The preferred basename remains
`.betterleaksignore`, then `.gitleaksignore`. Personal findings cannot be dismissed.
A worktree entry also dismisses the same file/rule/line in history patches across
commits, including later values at that location: upstream checks this global
fingerprint before the commit-qualified fingerprint. Use the latter when only
one reviewed commit should be dismissed. Neutral scan-copy names in round 2p do
not change this history behavior. See the
[copied scanner details](../../template/files/docs/reference/scanner-details.md#worktree-secret-dismissals-in-depth).

## S2: Git identities and remaining message limits

Both tiers cover scoped commit, annotated-tag and nested-tag message bodies.
Round 2o adds each commit's embedded mergetag messages, identified by the enclosing
commit ID and embedded-message line. `mergetag-message/<full-commit-ID>:<rule>:<line>`
dismisses matching secret rule/line findings across embedded messages of that
commit. Personal message findings cannot be dismissed.

Author, committer and tagger name/e-mail fields are not scanned. Review them
separately. Other non-identity headers, including custom and `gpgsig` headers,
remain outside scope; `encoding` is inspected only for decoding support.

Invalid UTF-8, NUL-containing message text, non-UTF-8 encoding headers and Git
message objects over 8 MiB stop as NOT RUN. Case-insensitive `UTF-8` and `utf8`
headers are accepted. Empty messages are valid input. The message reader requires
Git 2.36 or newer; missing batch support is NOT RUN.

Git notes (`refs/notes/*`) are scanned as patches when in scope: manual scans,
creation scans and notes-ref updates. A branch-only update does not add notes.
Unreachable objects not explicitly pushed and reflogs remain outside scope.
See [ADR 0041](../adr/0041-pad-scanner-text-inputs.md), which amends ADR 0040.

## S3: Type, name, archive and binary boundaries

[ADR 0042](../adr/0042-close-text-scan-skip-paths.md) corrects ADR 0041's false
262-byte signature-prefix claim. Both tiers now use one shared padding choice:
511 spaces plus a newline, with one extra space only when the normal copy would
put `CD001` at ISO 9660's fixed offset 32769. Either form adds exactly one line;
reports and translated secret ignores retain original lines. A padding-line
finding fails closed. This corrects the reproduced ISO skip.

Git-text worktree files with class (a) binary/media/document/archive names receive
neutral private names, including type-named directory components. Reports and
ignores map back to real paths. Archive-named directories such as `pack.zip/`
trigger neither route and retain their names. Class (b) rules such as matching
lock files, vendored/generated trees and environment/library paths retain
upstream skips; ADR 0042 lists the source rules and their precise scope.

Worktree files with a NUL in the first 8,000 bytes keep their original names and
bytes and retain upstream binary handling, including possible skips. A small
real archive with no NUL in that prefix is not unpacked; see S4. Upstream skips
empty files; empty messages are valid input.
None of these checks establishes coverage of all encoded/archive/binary content,
removes the accepted secret-filter limit or proves absence of sensitive data.
Historical round-2n/2o coverage claims must be read with this correction and the
[round-2p evidence](round-2p-validation.md).

## S4: History names, small archives, path substrings and TMPDIR

Recorded in round 2q. [ADR 0043](../adr/0043-scan-copy-canary-and-scanner-stop.md)
covers the scan-copy canary. Further scanner findings go to this page unless
they are high severity or let a whole tier report PASS without scanning.

**History names.** Tier 1 does not secret-scan history patches of text files
named like images, fonts, documents, or `.bin` and `.gem` types. Those names
are upstream's path allowlist. Archive-named history patches are scanned:
`notes.zip`, `notes.gz`, `secret.mz` and `notes.tar.md` are found in git mode.
`make check` still scans the current content of a skipped name.
If such a file ever held text that was later changed or deleted, review
`git log -p --all -- <file>` by hand before pushing, and treat any secret
found there as leaked.

**Small archives.** A small real archive with no NUL byte in its first 8,000
bytes is scanned as text and not unpacked. Members are not scanned as separate
files. Unpack it and scan the members, or review them by hand. An archive Git
treats as binary can still be unpacked by upstream, and a member can still be
skipped by type.

**Path substrings.** `gitleaks.toml`, `verification-metadata.xml` and
`Database.refactorlog` match anywhere in a path, not only as file names. The
last pattern's dot matches any one character. Rename the path or review the
file by hand. Tier 1 will not scan a matching path.

**Unread scan copy.** If tier 1 prints `tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)`
and fails, the scanner did not read the temporary copy. That happens when
`TMPDIR` is under a dependency or virtual-environment folder (`node_modules/`,
`venv/lib/` and similar), or the path contains `gitleaks.toml`,
`verification-metadata.xml`, a `Database.refactorlog`-like name, or
`*.dist-info`. Point `TMPDIR` at an ordinary temporary directory and run the
check again. That stop is not a pass.
[Round-2q evidence](round-2q-validation.md).

**Notes.** Under `PYTHONUTF8=0` and a C locale, a generated repository's `make check` fails in `tools/catalogue.py` (`read_text()` without encoding).
Under the same locale, `check.py` `structure()` skips non-ASCII files.
Both line translators use Python `strip()`, which also strips `\x1c`–`\x1f`, where Go's `TrimSpace` does not.
