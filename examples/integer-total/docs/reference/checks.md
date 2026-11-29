# Check inventory

Run `make check` locally, from both Git hooks and in any CI. Python 3.11+,
Git 2.36+, make and the exact scanner in `tools/scanner-pin.json` are
required. The gate never downloads. Formatting, links, instruction drift,
privacy, Conventional Commit history, standards and tailored
`tools/project_checks.py` checks run in order.
The gate requires six root ignore rules and checks all scanned `.gitignore`
files for negations; it may refuse harmless exceptions under ignored parents (T2-5).

The privacy check runs a secret scan with the pinned upstream secret
rules (tier 1), a personal scan with only your own rules (tier 2)
and an infrastructure file check (tier 3); both scans run even when
the first reports findings. Set `PROJECT_PRIVACY_FILE` to a file
outside every repository, never commit its path or contents, and
fill it by running `make privacy-init` yourself.
For a step-by-step guide, see [personal-rules.md](personal-rules.md).

Run `make history-scan` to run both scans over all reachable history:
every commit, tag and message reachable from your local refs. The
pre-push hook scans what you push and then runs `make check`.

## Photo and document metadata

The gate checks current tracked and nonignored untracked files, including binary
files: JPEG, PNG, WebP, GIF, SVG, Office/ODF documents and PDF metadata.
It reports kinds and places, never values. Unsupported photo formats fail;
convert them first. Video, audio and visible PDF/Office text are not checked
against personal rules. Existing history keeps its metadata; rewriting it
needs the owner's decision.
After the user's OK, run `make strip-metadata FILE=path` (quote paths with spaces).
It backs up the original in `.tmp/metadata-backup/`, then writes and re-checks.
Resolve document comments and tracked changes in the program. Export PDFs as
clean copies; PDF cleanup here awaits a reviewed library and owner decision.
Only exact `metadata_files` paths covered by an accepted `metadata_adr` are
exempt; they warn each run. See [details](scanner-details.md#photo-and-document-metadata).

## Results

- PASS: the check ran and found nothing. A pass is not proof that
  nothing exists.
- FAIL: the check ran and found a problem. Fix the problem and run the
  check again.
- NOT RUN: the check did not run; never read it as a pass. The message
  says what is missing: obtain the pinned scanner with `make scanner`
  or your chosen route, point
  `PROJECT_PRIVACY_FILE` at your rules file, or point `TMPDIR` at an
  ordinary temporary directory (see the details page), then run the
  check again.
- Blank-rules warning: your personal rules file is empty. Names and
  similar identifiers stay unchecked; passwords, tokens and
  infrastructure checks still run. Run `make privacy-init` and choose
  values, or confirm that you go without them.

## Dismissing a false secret finding

First make sure the finding is false: suppressing a finding does not
make a real secret safe. For a real secret, stop, rotate it and follow
your security process; removing it from history needs a separate
owner-authorized cleanup.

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
