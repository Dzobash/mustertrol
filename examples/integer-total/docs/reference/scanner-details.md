# Scanner details

Background for the short [checks page](checks.md): how the privacy scans
work inside. The checks page covers what runs, what the results mean, the
dismissal entry forms and the short list of limits; this page holds the
internals and the full accepted limits.

## Personal rules

Choose a file outside every repository and set `PROJECT_PRIVACY_FILE`
locally. Never commit its real path or contents. Run `make privacy-init`
yourself. The helper shows typed values and each offered local value, so
you can spot mistakes. It first displays a notice and waits for Enter:
run it once in a private place, not during a screen share or recording
or where others can see. Both input and output must be real terminals;
pipes and redirected output are refused before the interview. Agents
never run it or supply real values. It offers Git name/e-mail, login,
home and host values for you to accept or skip. Enter as many values
per category as needed; an empty answer finishes or skips that
category. C0, DEL and C1 controls are refused before displaying local
offers or saving typed values. The closing summary shows only
categories and counts.

Choose personal values or confirm a blank file: going without leaves
names and similar identifiers unchecked; passwords, tokens and
infrastructure checks remain. For existing rules, choose keep and add or
start new, with replacement only after the final save confirmation;
existing blank rules can be kept blank. Every proposed blank save shows
the going-without explanation, including an empty add/start-new draft;
replacement confirms the old rule count with singular/plural wording.
Repeated values in another letter case are kept once.

The helper creates a file or explicitly converts a legacy
one-literal-per-line file. Converted values use the Other category. It
shows the count and asks before saving. It refuses repository paths,
symlinks, nonregular or insecure existing files and changes made during
the interview. Refusals distinguish permissions, ownership, repository
paths, symlinks, invalid rules, a file changed during the interview and
missing terminals. Each message is fixed text, with no path or value.
Files are saved atomically with mode 0600; newly created directories use
0700. No value goes into command arguments. You choose any storage or
sync mechanism.

The rules contain only category-number IDs, category descriptions and
escaped, case-insensitive literal regexes. Word boundaries apply at
ASCII word ends. There are no keywords, extensions, filters or
validators. Empty rules warn on every check and protect no identity.
Invalid or legacy rules block until you convert them. Missing rules,
missing scanners and version mismatches also block.

## Separate secret and personal scans

Run 1 uses the pinned Betterleaks v1.10.1 upstream secret rules
unchanged. Run 2 explicitly selects only personal rules, so it cannot
inherit upstream's placeholder filter. Both run even when the first
reports findings. Each finding prints its tier, rule ID, file and line;
history also prints a validated 12-digit hexadecimal commit ID. JSON
reports go to captured stdout; no report file is written to disk.
Scanner diagnostics and source lines are withheld, including on errors.
Before personal scans, both `.betterleaksignore` and `.gitleaksignore`
are checked: an entry naming a `personal-<category>-<number>` rule fails
with the ignore filename and physical line only. Secret-rule entries
are left alone. Nonregular, symlinked, unreadable or invalid-UTF-8
ignore files fail closed; blank/comment lines remain comments.
Ambiguous entries are checked conservatively for personal rule IDs.
Ignore-file contents are scanned too. Personal history scans the
repository directly, including the same local refs and worktree HEADs
as the secret run. Inline allow comments cannot suppress personal
findings either. Tier 3 keeps its infrastructure heuristics: public
blocks and private warns outside the exact accepted ADR paths.

## Scan copies and the canary

Every secret scan of the distributable worktree copies the input into a
private temporary scan copy and writes one canary file into it,
`scan-canary-<random>.txt`, containing a synthetic token that the
`github-pat` rule must find. If the scanner's report does not show
exactly one `github-pat` finding on the canary, the scanner did not read
the copy and tier 1 stops as NOT RUN; the canary finding itself is
removed from the results.

## Text padding and neutral names

The pinned scanner can skip a whole directory-scan input by file type
or name, even if its content is text. Both tiers add a line of 511
ASCII spaces and a newline (512 bytes) before each commit, tag and
embedded mergetag message, and before each worktree file that Git would
treat as text (no NUL in its first 8,000 bytes). If that would place
`CD001` at ISO 9660's fixed byte offset 32769, the padding has one
extra space (513 bytes). Only private copies are changed. Reports
subtract the one padding line; findings on it fail closed.

Git-text worktree files named like binary, media, document or archive
types (for example `data.bin`, `icon.svg`, `photo.png`, `notes.zip`,
`notes.gz` and `notes.tar.md`) receive neutral scan-copy names.
Type-named directories such as `images.png/` are handled too;
archive-named directories such as `pack.zip/` keep their names because
the archive route checks only a file's base name. Findings and secret
dismissals still use the original repository path and line.

Other upstream name rules remain active, including matching lock files,
vendored/generated trees, Go module files and Python environment/library
trees. Files with a NUL in the first 8,000 bytes keep their original
names, bytes and upstream binary/type handling, including possible
skips and unshifted lines. A small real archive with no NUL in its first
8,000 bytes is scanned as one text file and is not unpacked, so a secret
that exists only inside a member is missed. Unpack that archive and
check the members, or review them by hand, before you rely on the scan.
An archive Git treats as binary can still be unpacked by upstream, and a
member can still be skipped by type. Upstream skips empty files; empty
messages are valid input. Padding does not change Git patch scanning or
remove the other detection limits. A pass is not proof of complete
detection.

## Skip classes

History patches of text files named like images, fonts, documents, or
`.bin` and `.gem` types are not secret-scanned by tier 1. Those names
are upstream's path allowlist. Archive-named history patches are
scanned: `notes.zip`, `notes.gz`, `secret.mz` and `notes.tar.md` are
found in git mode. `make check` still scans the current content of a
skipped name. If such a file ever held text that was later changed or
deleted, review `git log -p --all -- <file>` by hand before pushing,
and treat any secret found there as leaked.

Three upstream skip rules match anywhere in a path, not only as the
file name: `gitleaks.toml`, `verification-metadata.xml` and
`Database.refactorlog`. The last pattern's dot matches any one
character. A path that matches is not scanned by tier 1. Rename the
path, or review that file by hand, before you treat the check as
covering it.

If tier 1 stops with `tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)`, the scanner did not read the temporary copy, so
the check did not run. This happens when `TMPDIR` sits under a
dependency or virtual-environment folder, such as `node_modules/` or
`venv/lib/`. It also happens when that path contains `gitleaks.toml`,
`verification-metadata.xml`, a `Database.refactorlog`-like name, or
`*.dist-info`. Point `TMPDIR` at an ordinary temporary directory and
run the check again. Do not read that stop as a pass.

## Worktree secret dismissals in depth

The checks page shows the entry forms. The adapter translates selected
worktree entries into a private generated ignore file (0600 under a
0700 directory) and passes it to tier 1 through
`--gitleaks-ignore-path`. The original repository is not changed.
Unpadded binary files keep their original line numbers in entries too.

A worktree entry is also upstream's global history-patch fingerprint:
it dismisses the same file, secret rule and line across commits,
including a later value there. For example, `notes.md:github-pat:2`
also dismisses that location in history patches. To dismiss only one
reviewed history finding, use its commit-qualified fingerprint,
`<full-commit-ID>:notes.md:github-pat:2`, instead. Review the scope
before adding an entry; suppressing a finding does not erase the
value.

Upstream loads ignores additively from the flag path (default: the
working directory) and the scan target, preferring `.betterleaksignore`
within each folder. The worktree target stays absolute, so relative
entries inside the scan copy cannot match its absolute fingerprints
without the adapter's translation. Symlinks, FIFOs and unreadable
ignore inputs fail closed. Tier 2 gets no repository ignore path;
personal findings still block, including on an inline-allowed line. Do
not treat a suppression as evidence that real sensitive data is safe.

For a finding in history, pause publication and follow the security
process for a real secret, including revocation or rotation where
needed. Personal data or secret removal from history needs a separate
owner-authorized cleanup. A verified false secret finding can use its
exact history fingerprint, including the commit identity, in the
ignore file. The history scan must then pass; an ignore entry does not
erase history or suppress personal findings.

## History scan and push scope

Run `make history-scan` for both tiers over all reachable local Git
refs. The pre-push hook covers every non-deletion input line: branches,
tags and other refs. If any creates a remote ref, it scans all local
refs plus every pushed object ID, without exclusions. Otherwise each
pushed ID is scanned minus its own remote ID when that commit exists
locally; an unknown remote means full ancestry for that line. Separate
per-line ranges prevent one ref's exclusions hiding another's new
commits. Only validated object IDs enter commands; ref names never do.
A pushed object that is missing or cannot be walked as a commit stops
the push as NOT RUN. Existing-branch history is scanned because
rebase, cherry-pick, merge, another clone or a skipped hook can create
commits without the commit hook. The hook then runs `make check`. Use
history-scan in the chosen scan schedule. Unborn or shallow
repositories fail as NOT RUN. Missing tools report NOT RUN; executed
findings report FAIL through the hook. Unreachable objects not
explicitly pushed, reflogs and Git identity fields are outside the
claimed scope; a pass is not proof that no sensitive data exists. Git
notes (`refs/notes/*`) are scanned as patches when their refs are in
scope: manual scans, creation scans and notes-ref updates. A
branch-only update does not add notes refs. Scheduled scans do not
expand a push's per-line update scope. No scan may pass
`--trust-local-git-config`: default Git configuration isolation must
stay on.

## Merge patches and costs

Every history run uses `--diff-merges=first-parent` with
`--full-history`. This renders merge patches against the first parent;
it does not limit walking side branches. A value introduced only
during merge resolution is scanned too. A branch value may appear at
its original commit and again at the merge; a verified false secret
finding may need an ignore entry for each commit. Personal findings
cannot be dismissed. Git 2.36 or newer is required; an unsupported
option or failed scan stops the check, never passes it.

The coordinator measured a synthetic 901-commit, 150-merge repository
(best of three): 0.29 s previously, 0.40 s with this option, 0.45 s
with `-m`. These are fixture timings, not a performance promise or a
new builder measurement.

## Commit, annotated tag and mergetag messages

Both tiers scan message bodies too. The manual scan includes every
reachable commit and every annotated tag in local refs. The push hook
uses the same commit scopes as the patch scan and follows every pushed
tag object, including tags of tags. A creation also includes local
tags. Author, committer and tagger names and e-mail fields are not
scanned: they come from Git settings and are visible in commits/tags.
Review those identities separately. Each commit's `mergetag` headers
also contribute their embedded tag messages, in the same commit scopes
and both tiers. Other non-identity headers, including custom and
`gpgsig` headers, stay outside scope; the `encoding` header is
inspected only to validate decoding.

Only message text is materialized in owner-only temporary files
(0600), under private temporary directories (0700), outside the
repository, and removed after success or failure. Empty messages are
valid input. Invalid UTF-8, NUL-containing messages and objects larger
than 8 MiB stop as NOT RUN. An `encoding` header other than
case-insensitive `UTF-8` or `utf8` also stops as NOT RUN before either
message tier runs, even when the stored bytes happen to be valid
UTF-8. Both tiers keep their usual rules and isolation; personal
messages cannot use inline allow comments or ignore entries to dismiss
findings. No message text or identity is printed. Output is, for
example:

```text
FAIL tier 2: personal-host-1 commit message 0123456789ab:3
```

`tag message` identifies a tag object's body; the ID is that tag
object, not its peeled commit. The line number is inside the message,
starting at 1. Obtain the full object ID before writing an ignore
entry. A `mergetag message` finding uses the enclosing commit ID and
the line inside that embedded message.

For a verified false **secret** finding, use the repository's
`.betterleaksignore` (or `.gitleaksignore` if no preferred file
exists), with the exact entry forms on the [checks page](checks.md).
The adapter translates these original-line entries into a private
generated ignore file and supplies it through `--gitleaks-ignore-path`
for the secret tier. Only the documented `commit-message/`,
`tag-message/` and `mergetag-message/` aliases are translated; other
entries are dropped from the message ignore copy. Unsafe or
invalid-UTF-8 message ignore inputs fail closed; directories are
checked with `fstat` before a text reader is created. For example,
`commit-message/0123456789abcdef0123456789abcdef01234567:github-pat:3`
dismisses only that secret rule/object/line. A mergetag dismissal
applies to matching rule/line findings across all embedded messages of
that commit. Personal rule IDs are refused by the message run's own
preflight, and the personal message run does not load repository
dismissals. A shared patch/message ignore refusal is reported once. An
ignore entry neither removes data nor makes a real secret safe.

Creation pushes use batches of at most 500 IDs to bound argument
size, without omitting any ID; only the first batch adds all local
refs. Duplicate object-ID update pairs are scanned once. An update
push costs two patch scanner runs per ref (shared pairs once), plus
two message scans over the combined message set. One isolated
`git cat-file --batch-command` process reads message objects per run;
type and the 8 MiB size limit are checked before requesting a body.
This requires Git 2.36 or newer; unavailable batch support stops as
NOT RUN. Large pushes still cost additional patch processes and object
reads; no download or network lookup occurs.

## Scanner setup and accepted limits

The check tries `.tools/betterleaks/betterleaks` first, then
`betterleaks` or `betterleaks-v1` on PATH. An existing local copy with
the wrong version blocks; PATH cannot hide it. Choose `make scanner` on
Linux x64/arm64 for an official, repository-local archive verified
against the pinned SHA-256, or a separately reviewed user-managed route.
An AI needs explicit download permission. Setup refuses a different
existing file. Archive signature verification is separate and is NOT
RUN by this script. No host package is installed.

The unchanged v1.10.1 secret filter can miss values containing `false`,
starting with `true` or ending with `null`, regardless of case. Personal
rules do not use that filter. Review the secret limit on every update,
a stable release with
[fix 415](https://github.com/betterleaks/betterleaks/pull/415), or
stable v2. The three earlier dependency alerts remain accepted by the
template owner on limited binary inspection evidence; re-check on
updates. The
[Git textconv advisory](https://github.com/betterleaks/betterleaks/security/advisories/GHSA-93cv-92xc-php5)
affects versions before 1.10.0 and is patched in 1.10.0.

The minimal rule fields need no format change according to the
[v2 migration guide](https://raw.githubusercontent.com/betterleaks/betterleaks/v2.0.0-rc.14/docs/v2_migration.md).
CLI commands and JSON reports do change; a v2 migration needs separate
review. No v2 binary is tested or approved here. Binary, encoded and
archived content have scanner-specific limits; the old raw-byte
literal check no longer runs. External links, anchors, complete
dependency scans, forge enforcement and human review need their own
evidence. Unavailable checks are never passes.

## Photo and document metadata

This separate standard-library check reads worktree files and index blobs,
including Git-binary files. Pre-commit runs both; pre-push also reads added or
changed blobs of commits the push target does not have yet, including
intermediate commits; unrelated staged files are not re-checked there. Git
passes the hook the remote name and push URL. A new branch has no old commit to
compare with. When that remote's tracking refs would exempt commits (the push URL
is its single effective fetch URL, no other push URL is set, the name has no `/`
or glob character and no other remote nests under it), the hook asks that remote
by name with `git ls-remote` and skips only commits reachable from tips it
advertises; a WARN line counts them. Git itself shows no prompt (no credential
helper, askpass, terminal or SSH passphrase prompt), though an SSH agent may ask
to confirm a key; the query never fetches missing objects, times out after 30
seconds and uses at most 4 MiB and 2,000 distinct tips. With a proxy, an own SSH
command, Git configuration or a namespace passed through the environment, a remote `proxy`,
`uploadpack`, `receivepack` or `vcs` setting, a remote helper URL (only https,
http, ssh, git, file, `user@host:path` and absolute paths are queried), or URL rewriting only in your
global Git config (the URLs then differ), the hook does not query and checks
every pushed commit.
In every other case, including a URL changed with `git remote set-url` or a
failed query, every pushed commit is checked. Up to ten commits that add a
flagged version are named, with a count of the rest. The
same pushed blobs get the tier-3 infrastructure check; public projects fail
and private projects warn, as for worktree files. A finding in a pushed commit
names the commit that added the file; only rewriting that commit removes it. Unchanged versions are parsed once per run. Detection uses content,
with the name as a hint. JPEG, PNG and WebP support cleanup; EXIF orientation
and colour data stay. GIF/SVG metadata is fail-only: remove it in your editor,
for example export as plain SVG. HEIC/HEIF, AVIF, TIFF and unhandled ISO-BMFF
formats fail with a conversion remedy. Old binary Office files fail as
unsupported: save as .docx/.xlsx/.pptx or PDF first. Office OOXML and ODF
properties, attached templates and printer settings are checked and cleaned. Embedded supported images are checked too, including
JPEG streams in PDFs (not inline images); Office/ODF cleanup strips embedded
image metadata.
Embedded Office/ODF packages fail and are not recursed into or stripped;
re-save without the object or use an accepted exact-file exemption.

PDF checks include Info, XMP, annotation authors, attachments and earlier
revisions. Ordinary creation/modification dates and Creator/Producer are warnings;
identifying paths make Creator/Producer fail. Other supported metadata findings
fail. Encrypted or unreadable supported files fail closed. PDF rewriting needs
a library whose maintenance and safety the owner has accepted; export a clean
copy from your PDF program for now.

`python3 tools/strip_metadata.py FILE…` or `make strip-metadata FILE=path`
cleans supported photos and Office/ODF files only after the user's OK. It refuses
external paths, symlinks and non-regular files, validates before writing, keeps
originals under ignored `.tmp/metadata-backup/`, writes atomically and re-checks.
Each backup folder contains an `original` file. Keep it private and retain it
until you have checked the cleaned file. The command prints removed kinds and
reminds you to run `git add <path>` to stage the cleaned file. JPEG cleanup drops bytes after the end marker, such as
extra pictures and motion photos; these are not part of the shown picture.
Document comments and tracked changes remain failures: resolve them in the
application rather than removing content automatically. Image comment metadata
is removable. Cleanup never edits history or adds/removes document zip parts.

`metadata_files` in `project.json` lists exact repository paths; `metadata_adr`
names an accepted `docs/adr/` record that covers each path in backticks. Empty
exceptions use `[]` and `null`. Invalid fields or an unaccepted record fail;
valid exceptions warn on every run and exempt only this metadata check.

Not checked: files inside plain `.zip` archives, SVG data-URI images,
video/audio, visible document text, metadata in history already on the push target,
inline images in PDFs, non-standard PDF Info keys (not reported when dropped),
scanned-image streams in PDFs (WARN only), and broader binary/encoded content. `make history-scan` remains
a secret/personal history scan, not a full binary metadata scan.
Removing metadata already in history needs an owner-approved history rewrite.
The conservative ignore-negation refusal (T2-5) still applies; this check does
not expand the inventory into ignored directories. For personal rules and
interruption recovery, see [personal-rules.md](personal-rules.md).
