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

Use a local template checkout at an exact new commit. Find the exact old
template commit whose manifest matches the recorded version. Use Git to read
the manifests and fixed files at both commits. Record both commit IDs and
versions in the update plan. If either revision is unavailable locally, stop
and ask the user to supply it; do not silently download it or use a moving
branch in place of the chosen commit.

Read the new version's validation page for the list of changed fixed files
per version and its validation limits. The existing pages are
[round 2k](docs/reference/round-2k-validation.md),
[round 2l](docs/reference/round-2l-validation.md),
[round 2m](docs/reference/round-2m-validation.md),
[round 2n](docs/reference/round-2n-validation.md),
[round 2o](docs/reference/round-2o-validation.md),
[round 2p](docs/reference/round-2p-validation.md),
[round 2q](docs/reference/round-2q-validation.md) and
[round 2r](docs/reference/round-2r-validation.md). Their evidence and changed-file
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
reviewed change to this procedure; do not guess their meaning.

Validate both lists before writing. Refuse escaping, symlinked or duplicate
source or target paths. Compare each existing old fixed file's bytes and
executable mode with its source at the old template commit. Show local edits,
missing files and mode changes to the user before replacing them. If an old
source cannot be found, stop; the version alone is not proof of its contents.
An existing target for a newly selected file is a collision, not permission
to overwrite a tailored or user-owned file.

Show the planned additions, replacements and mode changes. Separately list
every fixed target selected before that the new manifest no longer selects,
including conditional files deselected by changed answers. Remove those files
only with the user's explicit OK. If the user keeps one, record it as a
retained local file rather than part of the new fixed selection.

Never rewrite tailored files silently. Show each proposed change to the
README, requirements, decisions, language checks or forge configuration and
explain why it is needed. Show proposed `project.json` changes too. Wait for
the user's answer before changing tailored files, replacing locally changed
fixed files or removing old files. Resolve collisions with the user first.

## 3. Copy fixed files and apply agreed changes

Copy every selected new manifest entry's `source` from `template/` at the
chosen new commit to its `target` in the target repository, byte for byte,
preserving its executable mode. Do not copy the development root, this guide,
design material or files outside the selection. Do not tailor a fixed file.
If the user declines a required replacement, stop the update and report it
as incomplete; do not record the new template version as installed.

Compare every copied file's bytes and executable mode with the chosen new
source afterwards. Check the complete new selection, not just the files
listed as changed in a validation page. Apply only the agreed removals and
tailored changes. Preserve other project files and user decisions.

Update `project.json`'s `template_version` to the new manifest's value only
after the selected files match. Record confirmed new answers and any accepted
decision changes. Do not treat the template owner's decisions as decisions
for this repository.

## 4. Check, commit and review

Run `make check` and `make history-scan` in the updated target repository.
Neither command downloads missing tools. The user supplies their privacy
rules and obtains the reviewed tools by the chosen route; agents never run
`make privacy-init` on real data or open that file. Report each result as
PASS, FAIL or NOT RUN; an unavailable tool or user action is not a pass.
Do not weaken the gate or bypass hooks to finish an update.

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
