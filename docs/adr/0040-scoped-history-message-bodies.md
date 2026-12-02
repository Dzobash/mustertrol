# 0040: Scan scoped history message bodies

Status: Accepted (owner, 2026-11-28)
Supersedes: 0039
Amends: 0038

## Context

The owner confirmed round 2n: Q1–Q5, P1–P3 and message scanning. ADR 0039's
message-body exclusion is superseded here; patch ranges, merge diffs, direct
personal history and Git isolation remain. ADR 0038's helper confirmation is
extended to every empty draft. The scanner version and upstream rules stay pinned.

## Decision and scopes

Both tiers scan commit message bodies for the union of the patch scopes.
Manual runs include every reachable commit and annotated tag in local refs.
A creation includes all local refs and every pushed ID. Updates include only
new commits per line and every pushed annotated tag object, following nested
tag chains. Tag identity is the tag object's ID, not the peeled commit ID.
Bodies are extracted after the Git header/body separator; author, committer
and tagger names/e-mails are not scanned. These identities come from Git
settings and are visible in commits/tags; the user reviews them separately.

Git calls use the shared sanitized environment, fixed global/system config
isolation and `GIT_NO_REPLACE_OBJECTS=1`. Only validated lowercase object IDs
reach object commands. Duplicate update pairs are collapsed. Creation IDs are
batched in groups of at most 500, adding all local refs in the first batch only.
No ID is dropped; per-line update exclusions remain separate. Message objects
are deduplicated across the resulting scopes.

Only message bytes are written in temporary 0600 files under 0700 directories,
outside the repository, then removed on success/failure. Config files stay outside
the message directory. The scanner receives a relative directory target, so
message paths and fingerprints are stable. Empty bodies are valid empty input.
Invalid UTF-8, binary text and objects over the supported 8 MiB bound stop as
NOT RUN, never pass unscanned. A 2 MiB line plus later findings was confirmed
with the real scanner. Findings print tier, rule ID, message kind, 12-digit
lowercase object ID and message-relative line only. Text and Git identities
never reach diagnostics. Findings fail; missing capability/report errors are NOT RUN.

## False secret findings

The tagged [command source](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/cmd/root.go)
accepts an ignore file or folder through `--gitleaks-ignore-path`. The tagged
[detector](https://raw.githubusercontent.com/betterleaks/betterleaks/v1.10.1/detect/detect.go)
compares exact path/rule/line fingerprints. The real binary confirms relative
message files preserve those fingerprints across temporary directories.

Use the repository's preferred `.betterleaksignore` (fallback `.gitleaksignore`):
`commit-message/<full-ID>:<secret-rule-ID>:<message-line>` or
`tag-message/<full-ID>:<secret-rule-ID>:<message-line>`. The secret run passes
the repository folder as its ignore path and keeps upstream rules unchanged.
The personal run uses only personal rules, `--ignore-gitleaks-allow`, its usual
ignore-entry preflight and no repository dismissals. Personal IDs in ignore
entries are refused; personal message findings cannot be dismissed. A false
secret entry is not evidence that a real secret is safe or removed.

## Options and costs

1. Chosen: private message-body directory scans with the existing pinned scanner.
   No new dependency or service fee. Two message scanner runs are added over the
   combined message set. Updates also cost two patch runs per distinct ref/pair;
   creation batches add processes and Git object reads. Temporary disk holds the
   message set; each object is bounded to 8 MiB. Exit costs a reviewed adapter,
   file inventory and ignore-entry migration.
2. Feed full Git objects or formatted logs. Less extraction work, but scans identity
   headers or risks mixing object boundaries and line numbers; rejected.
3. Leave messages unscanned. Simpler but retains the owner-rejected gap. Changing
   the scanner or upstream rule config is outside the approved scope.

## Helper and review corrections

Every proposed blank save uses the going-without explanation and its own
confirmation, including empty add/start-new drafts. Replacement names the old
count, using `1 existing rule` versus plural counts. Case variants are stored
once, preserving the first rule; simple Unicode variants are merged without
collapsing multi-character expansions such as sharp-s and SS. The early save-race
check now has a regression independent of the later check. Tests remove the
shallow and per-revision guards and the explanation to establish failure.
Q1 deletes the side ref so first-parent walking demonstrably loses its value.

## Consequences

This closes message-body exclusion, not the scanner's other known detection
limits. Identity fields, reflogs and unreachable objects not explicitly pushed
remain outside scope. No real personal file or local-value source is accessed
by agents. No download, install, container operation or publication is authorized.

### Dated correction, 2026-11-29

The earlier preflight wording did not account for upstream's file-type skip of
valid UTF-8 text. Round-2n review reproduced that false pass in messages and
worktree files. [ADR 0041](0041-pad-scanner-text-inputs.md) amends this decision
with text padding, original-line ignore translation, encoding refusal and
mergetag scope. It also records notes/header/binary limits and Git 2.36 as the
new minimum. The secret run now receives a private translated ignore file,
rather than the repository folder described above.
