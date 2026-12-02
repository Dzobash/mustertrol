# Privacy scanner contract

`make check` selects tracked and nonignored worktree files. Symlink source
files fail. Ignored design references are not distributable files and remain
unmodified. Every diff also needs human privacy inspection.

1. Secrets use pinned Betterleaks upstream rules unchanged.
2. Personal identifiers use a second Betterleaks run with only an explicit
   external rules file, without extension, filters, keywords or validation.
3. Infrastructure retains heuristics for IPs, MACs, dotted internal hosts and
   non-example home paths. Reserved documentation ranges, loopback,
   `example.com`, `home.arpa` and `/home/you` are permitted. HTTP URLs are
   excluded as upstream references; inventory inside URLs needs human review.
   Exact designated paths need an accepted ADR. Other hits block public
   repositories and warn on private ones. Single-label hosts, encoded data and
   some domain suffixes are not detected.

The personal file must stay outside every repository with owner-only permissions.
Set `PROJECT_PRIVACY_FILE` to its absolute local path. The default is
`~/.config/<project-name>/personal-patterns.txt`. The privacy tools use the
optional `name` in `project.json` so named projects share the same default
across worktrees and checkout renames. Mustertrol uses
`~/.config/mustertrol/personal-patterns.txt`. If `project.json` or its `name`
key is absent, the tools use the checkout directory name. A default name must
be a string matching `[A-Za-z0-9][A-Za-z0-9._-]*`. An unsafe name or an
invalid or unreadable `project.json` blocks default path resolution. For copies
using the checkout name, set `PROJECT_PRIVACY_FILE` to reuse the same file
across worktrees or after renaming a checkout. As of round-2t-v28 (2026-12-02),
set it explicitly to keep using a file configured through
`MUSTERTROL_PRIVACY_FILE` or stored at the former shared default. Actual
locations never belong in committed answers. Record "external user-managed path".

Only the privacy scanner and user-run helper may read that file. Agents never
open, create, fill, convert or run the helper on real personal data. The user
runs `make privacy-init` in a private real terminal. Input and local offers
are visible to catch mistakes. A notice waits for Enter and says to avoid
screen sharing, recording and observers. Both input and output must be terminals;
pipes and redirected output are refused. Blank input finishes each category.
The user can add values or explicitly convert legacy literals. The closing
summary prints categories/counts only; no value is passed as an argument.
C0, DEL and C1 controls are rejected in typed values and before local offers
are displayed. Tests inject synthetic candidate providers; they never call the
helper's real local-value source.
The helper validates before writes, refuses unsafe destinations and saves
atomically in mode 0600. New directories use 0700. Refusals name the specific
permissions, owner, path, format, changed-file or terminal problem in fixed text
without paths or values. The user chooses storage/sync.
A user guide for the helper is in the copied
`docs/reference/personal-rules.md` (`template/files/docs/reference/`).

Rules use only category-number IDs, category descriptions and escaped
case-insensitive literal regexes, with ASCII word boundaries where appropriate.
Missing/invalid rules or unavailable/wrong-version scanners fail closed.
Empty rules warn every time; they protect no personal identifiers. Neither
visibility relaxes personal-data checks. Scanner JSON stays in memory; each
finding prints only tier, rule ID, repository file and line. Source context
and scanner error output are never relayed. No report file is created on disk.
Personal scans first validate both ignore filenames, rejecting entries in the
personal-rule namespace and unsafe file types. Messages contain only a fixed
reason, basename and physical line. Secret entries keep upstream behavior.
Ignore-file contents remain covered. History scans the repository directly,
without a mirror; inline allow comments cannot suppress personal findings.
See [ADR 0037](../adr/0037-direct-personal-history-and-ignore-entries.md).

`make history-scan` runs both tiers over all reachable local refs, with merge
patches, and fails on unborn or shallow history. The consumer hook scans every
non-deletion pushed ref: all local refs plus pushed IDs when any ref is new,
otherwise each line's new commits. The tier-3 infrastructure heuristics also
run over the added or changed blobs of pushed commits the target remote does
not have yet ([ADR 0051](../adr/0051-push-target-scope-and-history-tier-three.md)).
It then runs the same gate as `make check` with `--pre-push`, which checks the
worktree and leaves unrelated staged blobs to the commit hook. Use the full manual
scan in the chosen schedule. Unreachable objects not explicitly pushed, reflogs,
author, committer and tagger identity fields are outside the claim. Commit
and annotated-tag message bodies are scanned in the same scopes as patches. See
[ADR 0039](../adr/0039-merge-patches-and-pushed-objects.md). No scanner
command passes `--trust-local-git-config`.

The [copied scanner details](../../template/files/docs/reference/scanner-details.md#scanner-setup-and-accepted-limits) explain
setup, the unchanged secret-filter limit and other coverage limits.
[ADR 0034](../adr/0034-betterleaks-v1-10-1-and-personal-rules.md) records the pin
and owner decision. CI must supply only approved files outside the checkout;
never give fork PRs secrets or genuine patterns. Synthetic fixtures prove
wiring and selected detection behavior, never that the owner's data is safe.

[ADR 0040](../adr/0040-scoped-history-message-bodies.md) covers message-only
private temporary files, output without text, nested tags and stable secret
ignore fingerprints. Personal messages cannot be dismissed.

[ADR 0042](../adr/0042-close-text-scan-skip-paths.md) amends the padding and
name routes: Git-text scan copies use ISO-safe padding and neutral type names,
with original reported paths/lines. Real archive members, Git-binary files and
matching class (b) names retain upstream limits. A worktree secret ignore entry
also matches the same file/rule/line across history patches; use a commit-qualified
fingerprint when dismissing only one reviewed commit. See
[round-2p validation](round-2p-validation.md) for executed and unrun checks.
