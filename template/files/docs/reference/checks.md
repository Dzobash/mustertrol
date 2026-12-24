# Check inventory

Run `make check` locally, in both Git hooks and in CI. It needs Python 3.11+, Git 2.36+, make
and the exact scanner in `tools/scanner-pin.json`. It never downloads. It checks formatting,
links, instruction drift, privacy, Conventional Commit history, standards and `tools/project_checks.py` in order.
Six root ignore rules are required. Negations in scanned `.gitignore` files can fail even under ignored parents (T2-5).

Only projects using skills need copies. Link `.agents/skills/README.md` inline from `AGENTS.md`. Copy each skill folder
to `.claude/skills/` with identical names, bytes and executable bits. Keep top-level docs in the original tree only.
Reserved rule names like `CLAUDE.md` fail there. Nested repositories and symlinks fail in all tool folders, also if only
staged. Ignored rules and skills only give a warning with their path. Only a skill's own `SKILL.md` may start with a `---`
metadata header. `tools/instructions.py` names the other files allowed in `.agents/`; `AGENTS.md` must link rules inline.

Privacy checks use pinned upstream secret rules (tier 1), your personal rules alone (tier 2) and
infrastructure checks (tier 3). Both scans run even if tier 1 finds something. Set `PROJECT_PRIVACY_FILE`
outside all repositories. Never commit its path or contents. Run `make privacy-init` yourself
using [personal-rules.md](personal-rules.md).

`make history-scan` runs both scans on every commit, tag and message reachable from local refs.
Pre-push scans pushed content including tier 3, then runs `make check`. Tier 3 on an image
such as an Inkscape PNG often indicates metadata. Run `make strip-metadata FILE=path`.

## Photo and document metadata

The gate checks worktree files (tracked and nonignored untracked) plus index
blobs, including binary files. Pre-commit uses that gate; pre-push also checks
added/changed blobs of pushed commits (all of a new branch's), even when later
cleaned or deleted. A cleanup commit cannot clear that: rewrite the named commit
(reviewed ones need the owner's OK) or exempt the exact path through an ADR.
JPEG, PNG, WebP, GIF, SVG, Office/ODF and PDF findings show kinds/places only.
Unsupported photos and old binary Office files (`.doc`, `.xls`, `.ppt`) fail;
save old Office files as modern Office or PDF first.
After the user's OK, run `make strip-metadata FILE=path` (quote spaces).
It backs up in `.tmp/metadata-backup/`, writes and re-checks. Then run
`git add <path>` to stage the cleaned file. JPEG cleanup removes bytes after
the end marker (extra pictures/motion photos); they are outside the shown picture.
GIF: remove the comment in your editor. SVG: export as plain SVG. PDF: export a
clean copy from your PDF program. Resolve document comments, tracked
changes and embedded packages in the application; embedded packages are not stripped.
Not checked: files inside `.zip` archives; SVG data-URI images; video/audio;
visible document text; metadata in commits an updated branch already had; PDF Info keys
that are not standard (not read); inline images in PDFs. PDF scanned-image
streams (such as JBIG2 or CCITT) cannot be parsed and give a WARN.
History cleanup needs owner approval. PDF cleanup here awaits a reviewed library.
Exempt with a WARN each run: exact `metadata_files` in an accepted `metadata_adr`; in pushed
checks, exact `published_blobs` versions in an accepted `published_blobs_adr`. See [details](scanner-details.md#photo-and-document-metadata).

## Results

- PASS: the check ran and found nothing; this does not prove absence.
- FAIL: the check found a problem. Fix it and run the check again.
- NOT RUN: never a pass. Follow the missing-capability message: obtain the
  pinned scanner through your chosen route, set `PROJECT_PRIVACY_FILE` to
  your rules file, or set `TMPDIR` to an ordinary temporary directory, then retry.
- Blank-rules warning: your personal rules file is empty. Names and
  similar identifiers stay unchecked; passwords, tokens and
  infrastructure checks still run. Run `make privacy-init` and choose
  values, or confirm that you go without them.

## Dismissing a false secret finding

Suppress only verified false findings. For real secrets, stop, rotate them and
follow your security process. History cleanup needs separate owner approval.

For a verified false secret finding in a file, add an inline
`gitleaks:allow` or `betterleaks:allow` comment, or an entry in
`.betterleaksignore` (`.gitleaksignore` as fallback):

```text
<repository-relative-file>:<secret-rule-ID>:<original-line>
```

The same entry also dismisses that file, rule and line in history
patches. To dismiss only one reviewed history finding, use its
commit-qualified form:

```text
<full-commit-ID>:<repository-relative-file>:<secret-rule-ID>:<original-line>
```

For a verified false secret finding in a commit, tag or mergetag
message, use:

```text
commit-message/<full-object-ID>:<secret-rule-ID>:<message-line>
tag-message/<full-object-ID>:<secret-rule-ID>:<message-line>
mergetag-message/<full-commit-ID>:<secret-rule-ID>:<embedded-message-line>
```

Use the exact relative path without a leading `./`, and a positive
decimal line number without leading zeros; a history finding prints a
12-digit commit ID, so obtain the full object ID before writing a
history entry. A wrong file, rule or line does not dismiss the
finding. Personal findings cannot be dismissed: remove or change the
value instead.

## Known limits

- The pinned secret filter can miss values containing `false`, starting
  with `true` or ending with `null`. A passing scan never proves absence;
  review diffs before pushing and re-check the limit on updates.
- Small archives Git treats as text are not unpacked, so a secret only
  inside a member is missed; unpack and check the members, or review
  them by hand. Archives Git treats as binary retain upstream handling.
- History patches of files named like images, fonts, documents, `.bin`
  or `.gem` are not secret-scanned. Review `git log -p --all -- <file>`
  by hand and treat any secret found there as leaked.
- Paths matching `gitleaks.toml`, `verification-metadata.xml` or
  `Database.refactorlog` anywhere in the path are skipped by tier 1;
  rename or review them by hand.
- Upstream name skips include matching lock files, vendored trees and
  environment folders. Review skipped files by hand; see
  [the details](scanner-details.md#text-padding-and-neutral-names).
- Git author, committer and tagger identities are not scanned; review
  them separately.
- Empty personal rules protect no identity; run `make privacy-init`.

For how the scans work inside (padding, neutral names, skip classes,
merge patches and costs, message scope, the scan canary, scanner setup
and the accepted limits), see [scanner-details.md](scanner-details.md).
