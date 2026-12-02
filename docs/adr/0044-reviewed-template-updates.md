# 0044: Update repositories with a reviewed copy plan

Status: Accepted (owner, 2026-11-29)
Supersedes: 0028

Supersedes: only ADR 0028's sentence that "an update guide is outside this
round". Its creation route and reviewed branch changes remain.
ADR 0011's historical Copier update mechanism remains superseded by 0028.

## Context

The post-round-2p council ranked an update path after a kickoff trial and a
smaller copied checks page. Trial 1 found five small kickoff wording gaps;
round 2r addresses them and adds the missing guide. Repositories already
record `template_version` and answers in `project.json`. The manifest defines
fixed files; tailored files belong to the user. Validation pages record
changed fixed files and evidence limits across versions.

The round-2r brief proposes a guide using only Git and file access. No
generator, container, new dependency or update service is needed. The owner
accepted the guide on 2026-11-29, including `template_commit` and the
candidate-commit rule.

## Decision

Keep [UPDATING.md](../../UPDATING.md) in the template root, outside the copied
selection. Read the recorded version and answers, resolve exact local old
and new template commits, and work on a new task branch. Ask for new required
answers. Select fixed files with the new manifest and confirmed answers,
using the same unconditional/AI-tool rule as creation.

When the source is a Git checkout, record `template_commit`, the full commit
ID used for the copy. On a later update, use that commit when its manifest
carries the recorded version. When `template_commit` is absent, use the
candidate-commit rule. List locally reachable commits with that version.
Compare each selected fixed file's presence, bytes and executable mode, and
keep an exact match. Compare modes with `git ls-tree`, not `git show`.
Several exact matches are equivalent. A file that matches any candidate is
not a local edit. If no candidate matches, show the closest and the differing
files, and wait. Do not infer local edits from the version string alone.

Compare old selected files with their old sources to expose local edits.
Show them before replacement. Copy the new selection byte for byte with its
executable modes and compare afterwards. List old selected files that the new
selection drops; removal needs the user's explicit OK. Show and explain
tailored-file changes and wait for the user. No automatic merge of local
fixed-file edits is offered. If the user declines a required replacement,
the update stays incomplete and the recorded version stays old.

Update `template_version` after copy verification. Run `make check` and
`make history-scan`, report PASS / FAIL / NOT RUN, and review the exact commit
as in KICKOFF §5. Use the validation pages as the changed-fixed-file lists
per version, checking the actual chosen pair with Git. Existing publication,
licence, data-permission and container boundaries remain.

## Options and costs

1. Recommended: a manual, AI-assisted Git and file-copy guide. No service fees
   or extra runtime; each update costs comparisons, user decisions, checks
   and review. Exit is ordinary owned files and Git history, with no service
   or generator state to remove.
2. A generator or automatic merge tool. Adds a dependency, maintenance and
   conflict behavior that need a separate design and review. It could save
   repetitive work, but switching away costs removal of that tool and its
   metadata. Not proposed for this round.
3. No update guide. No implementation cost now, but each user must reconstruct
   the copy rules and drift checks. Later adoption costs that reconstruction
   and any accumulated local drift. Not recommended.

## Consequences

The guide makes additions, removals, local fixed-file edits and tailored
changes visible. Copies from Git record `template_commit`. Copies without it
use the candidate-commit rule before any file is called locally edited. The
guide cannot resolve conflicts or prove a real consumer update by itself.
Missing old revisions stop drift verification. Checks still need
the project's recorded tools; missing checks are NOT RUN. No download or
publication is authorized by the guide. Revisit after a real update trial,
new manifest conditions or evidence of a missed user-owned change.
