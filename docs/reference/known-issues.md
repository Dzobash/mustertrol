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

- Licence, mustertrol identity and disclosure route remain Proposed; no publication.
- Fixed files, answer policy and stdlib assembly tests exist; actual language
  setup, structured-logging instrumentation and real-project kickoff trials
  still need user-specific choices and execution. Logging is not applicable when nothing runs, for any profile.
- The development checkout's real-scanner gate is NOT RUN beyond the missing
  synthetic external file. A separate gate with scanner doubles verifies wiring;
  real scanner evidence is limited to the authorized synthetic scratch sample.
  See [round-2i validation](round-2i-validation.md). No owner's data was scanned.
- Tier-3 detection is heuristic; URLs, single-label hosts and encoded data need
  human review. Unfilled external starter patterns warn and protect no real identity.
- Full dependency vulnerability/licence scans, real-owner history, external links,
  Markdown anchors and comprehensive Python style checks remain NOT RUN.
- A standard-library example and introductory README now ship. Fixed stacks,
  forge files, the consumer container module and update guide remain deferred.
  The example language check is separate from the synthetic scanner evidence.
  Hosted CI/native security,
  live enforcement, deployment, restore and cross-platform behavior are NOT RUN.
- Fixed imports cover the existing Claude/Gemini adapters only. Other tools and
  memory opt-in need current documentation and separately reviewed adapters;
  tool files alone never enforce data permissions or command boundaries.

Fixes need reproducing checks. Upstream workarounds require a tested ADR
exception with owner role and removal condition. Never weaken a refusal to
turn an unavailable check into a pass.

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

The unchanged secret adapter scans a temporary directory, so directory-scan
fingerprints contain temporary absolute paths. Use a reviewed inline allow
comment for a worktree false positive. A verified history false positive can
use its stable commit fingerprint in a scanner ignore file. Personal scans
honor neither suppression. See the [copied checks page](../../template/files/docs/reference/checks.md).

## S2: Git identities and remaining message limits

Round 2n adds commit and annotated-tag message bodies in both tiers, including
nested tags and the pushed commit scopes. This closes round 2m's message-body
limit. Author, committer and tagger name/e-mail fields are not scanned: they come
from the user's Git settings and are visible in commits/tags. Review these fields
separately; a passing scan does not establish their safety.

Invalid UTF-8, binary message text or Git message objects over 8 MiB stop as
NOT RUN rather than passing unscanned. Empty messages are valid empty input.
Unreachable objects not explicitly pushed and reflogs remain outside scope.
See [ADR 0040](../adr/0040-scoped-history-message-bodies.md) for storage, scope,
secret-only ignore entries and the retained scanner detection limits.
