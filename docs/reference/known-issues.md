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
- The actual gate stops at absent external patterns. Its downstream secret,
  history, catalogue, assembly and unit stages are NOT RUN through that gate.
  Separate unit runs use only synthetic temporary patterns. With the real
  environment all sample gates fail as NOT RUN because the scanner is unavailable;
  scanner-double passes prove wiring only.
- Tier-3 detection is heuristic; URLs, single-label hosts and encoded data need
  human review. Unfilled external starter patterns warn and protect no real identity.
- Full dependency vulnerability/licence scans, history secrets, external links,
  Markdown anchors and comprehensive Python style checks remain NOT RUN.
- A standard-library example and introductory README now ship. Fixed stacks,
  forge files, the consumer container module and update guide remain deferred.
  The example runtime pin differs from this test environment; its exact-pin
  language gate is NOT RUN here. Hosted CI/native security,
  live enforcement, deployment, restore and cross-platform behavior are NOT RUN.
- Fixed imports cover the existing Claude/Gemini adapters only. Other tools and
  memory opt-in need current documentation and separately reviewed adapters;
  tool files alone never enforce data permissions or command boundaries.

Fixes need reproducing checks. Upstream workarounds require a tested ADR
exception with owner role and removal condition. Never weaken a refusal to
turn an unavailable check into a pass.

## S1: Betterleaks v1.10.0 detection limit (accepted)

The unchanged upstream filter can miss secrets containing `false`, starting
with `true`, or ending with `null`, regardless of case. The owner accepted
option 2 on 2026-11-10: use the release as shipped, without corrected filters,
rebuilds, another scanner or a v2 candidate. The alternative inspected scanner
has the same defect. A pass is not proof that no secret exists. See
[ADR 0031](../adr/0031-betterleaks-new-maintenance-flag.md) for sources, reasons
and the three accepted dependency-version alerts. Re-check on every update,
a stable release containing upstream fix 415, or v2 becoming stable.
