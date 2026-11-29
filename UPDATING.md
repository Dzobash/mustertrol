# Update a repository made with mustertrol

Follow this guide when the user asks to update an existing repository from an
older template version. It lives in the template checkout and is not copied
into new repositories. Preparing the changes needs only Git and file access;
running the checks also needs the project's recorded tools. There is no
automatic update or merge tool. The repository's rules, data permissions and
user decisions still apply. An update does not authorize publication.

## 1. Establish the old and new versions

Read the target repository's AGENTS.md and accepted decisions first. Read
`template_version` and the recorded answers from its `project.json`. Do not
guess a missing version or answer. Ask the user to resolve missing records.
Never read the external personal-pattern file or put personal values in a
plan, decision record or commit.

Use a local template source at the chosen new version. For a Git checkout,
choose an exact new commit; a non-Git source has no commit ID to record.
Each change to fixed files or their selection changes `template_version`
([ADR 0045](docs/adr/0045-template-version-scheme.md)). Git tags mark releases
once the template is published. A tag is not required to copy a local commit,
and it does not replace `template_commit`. Older history reused one version
string across commits with different fixed files. Use local template Git
history to choose the old commit with these rules before planning replacements:

- **(a)** If `project.json` records `template_commit`, use that full commit ID.
   Check that its manifest has the recorded `template_version`. A missing
   commit or inconsistent record needs the user's help, not a guessed substitute.
- **(b)** Otherwise, list every locally reachable commit with the recorded version.
   Run these commands in the template checkout, replacing `COMMIT_ID` with
   each full ID from the first command:

   ```sh
   git rev-list --all
   git ls-tree -r COMMIT_ID
   git show COMMIT_ID:template/manifest.json
   ```

   Compare executable modes with `git ls-tree`, not `git show`. `git ls-tree`
   prints `100755` for an executable file and `100644` for one that is not.
   `git show` prints file bytes and omits the mode, so use it only to read
   those bytes, including the manifest JSON. Read each manifest as JSON;
   retain every commit whose `template_version` equals the recorded value.
   Ignore commits with no manifest. A search only for changes to the version
   line is insufficient: later commits can change fixed files without changing
   that line. Complete local history is needed; if it is incomplete, ask the
   user to supply it without silently downloading. For each candidate, use its
   manifest and the repository's recorded answers to select fixed files by the
   rule in §2. Validate candidate paths as in §2 before reading sources or
   targets. Compare every selected target's presence, bytes and executable
   mode with that candidate's source. Take the mode from `git ls-tree`. Use a
   union of all candidates' fixed targets to check the inventory too: an
   existing fixed target not selected by this candidate is also a difference.
   Use a candidate matching the complete fixed selection. Several exact
   matches are equivalent; record which one you use.
- **(c)** Never call a file locally edited if its bytes and executable mode match
   the same target path in any candidate. Report it as matching that candidate,
   even if a different candidate is chosen as the overall baseline.
- **(d)** If no candidate matches every selected fixed file, show the user the
   closest candidate and all differing files, including missing files and
   mode changes, and wait. Use the fewest differing fixed targets to find
   the closest; show ties too. Group candidates with identical selected fixed
   trees (target paths, bytes and executable modes). Show one line per group,
   with its commit IDs and differing files. Explain which differences match
   other candidates. Do not infer local edits or choose a baseline from the
   version alone. Continue only after the user resolves the baseline and differences.

Use Git to read the old manifest and fixed files at the chosen old commit,
and the new commit when one exists. Otherwise read the provided non-Git
source's new manifest and files. Record the chosen old full commit ID, the
new full commit ID when available, both versions and any missing provenance
in the update plan. If a needed revision or source is unavailable locally,
stop and ask the user to supply it; do not silently download it or substitute
a moving branch.

Read the new version's validation page for the list of changed fixed files
per version and its validation limits. The existing pages are
[round 2k](docs/reference/round-2k-validation.md),
[round 2l](docs/reference/round-2l-validation.md),
[round 2m](docs/reference/round-2m-validation.md),
[round 2n](docs/reference/round-2n-validation.md),
[round 2o](docs/reference/round-2o-validation.md),
[round 2p](docs/reference/round-2p-validation.md),
[round 2q](docs/reference/round-2q-validation.md),
[round 2r](docs/reference/round-2r-validation.md) and
[round 2s](docs/reference/round-2s-validation.md). Their evidence and changed-file
lists describe those versions; use Git comparisons for the chosen pair.
The new manifest, rather than an old inventory, determines what to copy.

Check for uncommitted work and leave it untouched. Start a new named task
branch in the target repository before making changes; never update on main.
Agree with the user how to preserve any existing work before proceeding.

## 2. Show the copy plan and ask for missing answers

Compare the new manifest's `required_answers` with the recorded answers. Ask
for every new required answer before copying; never supply it silently.
Show any other new choice needed by the update, with alternatives, costs and
one recommendation, as in [KICKOFF](KICKOFF.md#3-show-the-full-plan-and-wait-for-confirmation).
Read the existing decisions before proposing changes to them. Complete the
maintenance review in KICKOFF before recommending a changed tool or pin;
missing evidence is NOT RUN. Keep that evidence in the ADRs.

Build two fixed-file lists: the old manifest with the old recorded answers,
and the **new manifest** with the confirmed answers for the update. Use the
[same selection rule as creation](KICKOFF.md#4-copy-the-tested-files-and-write-the-project-specific-parts):
select every entry without a `when`, plus each entry whose
`ai_tools_contains` value appears in `ai_tools`. Unknown conditions need a
reviewed change to this procedure; do not guess their meaning. Compare the
new manifest's `tailored_files` with the old fixed targets to identify files
that moved to user ownership.

Validate both lists before writing. Refuse escaping, symlinked or duplicate
source or target paths. Compare each existing old fixed file's bytes and
executable mode with its source at the chosen old commit. Take the mode from
`git ls-tree`, not `git show`. Follow §1's candidate
rules before calling a difference a local edit. Show all differences,
missing files and mode changes to the user before replacing them. If an old
source cannot be found, stop; the version alone is not proof of its contents.
An existing target for a newly selected file is a collision, not permission
to overwrite a tailored or user-owned file.

Show the planned additions, replacements and mode changes. Read modes with
`git ls-tree`, not `git show`. Separately list every fixed target selected
before that the new manifest no longer selects, including conditional files
deselected by changed answers, but exclude every target in the new manifest's
`tailored_files`. Remove the remaining dropped files only with the user's
explicit OK. If the user keeps one, record it as a retained local file rather
than part of the new fixed selection.

A file that moved from fixed to tailored stays the user's file. Do not
replace it and do not delete it. In `round-2s-v1`, `mise.toml` and
`.gitignore` move this way. Propose pin changes in the user's `mise.toml`
and wait; the scanner pin stays in `tools/scanner-pin.json`. For
`.gitignore`, keep the user's other lines and add each required line that
`make check` names as missing. A later `!` line that puts one of those
required lines back also fails the check.
The six lines are `__pycache__/`, `*.pyc`, `.cache/`, `.env`, `.tmp/` and
`.tools/`. See the [negation-check limit](docs/reference/known-issues.md#t2-5-conservative-ignore-negation-check)
before changing an exception the check refuses.

Never rewrite tailored files silently. Show each proposed change to the
README, requirements, decisions, language checks or forge configuration and
explain why it is needed. To find needed changes, compare the example's
tailored files between the old and new template commits. With a non-Git new
source, compare its example with the old commit's example. Search the target's
tailored files for links to fixed files that moved or whose sections changed;
for example, scanner setup moved from checks.md to scanner-details.md.
These are prompts for review, not permission to copy the example's answers.
Show proposed `project.json` changes too. Wait for the user's answer before
changing tailored files, replacing locally changed
fixed files or removing old files. Resolve collisions with the user first.

## 3. Copy fixed files and apply agreed changes

Copy every selected new manifest entry's `source` from `template/` at the
chosen new commit (or provided non-Git source) to its `target` in the target
repository, byte for byte, preserving its executable mode. Do not copy the development root, this guide,
design material or files outside the selection. Do not tailor a fixed file.
If the user declines a required replacement, stop the update and report it
as incomplete; do not record the new template version as installed.

Compare every copied file's bytes and executable mode with the chosen new
source afterwards. Check the complete new selection, not just the files
listed as changed in a validation page. Apply only the agreed removals and
tailored changes. Preserve other project files and user decisions.

Update `project.json`'s `template_version` to the new manifest's value only
after the selected files match. Whenever the template source is a Git
checkout, also record `template_commit`: the full commit ID of that checkout
used for the copy (`git rev-parse HEAD`), matching the chosen new commit.
Verify the manifest and selected fixed sources match that commit before
copying. With a non-Git source, omit `template_commit` and report that the
next update falls back to §1 rule (b), the candidate comparison.
Record confirmed new answers and any accepted decision changes. Do not treat
the template owner's decisions as decisions for this repository.

## 4. Check, commit and review

Run `make check` and `make history-scan` in the updated target repository.
Neither command downloads missing tools. The user supplies their privacy
rules and obtains the reviewed tools by the chosen route; agents never run
`make privacy-init` on real data or open that file. Report each result as
PASS, FAIL or NOT RUN; an unavailable tool or user action is not a pass.
Do not weaken the gate or bypass hooks to finish an update.
Relax a missing-dependency failure only through a user-accepted ADR. Follow
[KICKOFF's install help](KICKOFF.md#5-run-the-first-check-set-up-hooks-and-report):
explain the purpose, pin and maintenance result, offer two or three exact
install routes and recommend one. Project-local installs need the user's OK
and ignored paths; system-wide installs are user-run. STD-32 still applies.

Inspect the diff for private data, then commit and review the exact commit
with the selected timing and reviewer count, as in
[KICKOFF §5](KICKOFF.md#5-run-the-first-check-set-up-hooks-and-report).
The model belongs in each AI commit's trailer. After review or push, fixes
are new commits and need new reviews. Pushes and merges follow the target
repository's permission rules; this guide grants neither.

Report old and new versions and commit IDs, copied files, byte/mode comparison,
approved removals, retained local files, tailored changes, answers, check
results, exact reviewed SHA, reviewer, findings, unrun checks and risks.
Separate the builder's checks from an independent review still to come.

## Limits

There is no automatic merge of local edits to fixed files. Show a locally
edited fixed file to the user before replacing it, even if the template's
version of that file has not changed. Preserve any needed local behavior
through a separate, agreed change; do not claim byte-equal copying while
keeping edits in a selected fixed file. Tailored files and project decisions
need human agreement. A missing old revision prevents a reliable drift check.
Local checks do not prove hosted CI, deployment, restore or production behavior.
