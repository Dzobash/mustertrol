# Round-2i validation

Historical evidence for `5b8938b`. The round-2j owner decision replaces the
helper input convention; see [ADR 0036](../adr/0036-visible-user-privacy-interview.md).

Model: GPT-6.1-Sol (OpenAI). Date: 2026-11-25. All privacy inputs are temporary
synthetic fixtures. The owner's real personal-pattern file was never accessed.
No container, host installation, push, remote or forge operation was performed.

## Scanner artifact

Exactly one release archive was downloaded via the scratch sample's own
`make scanner`, outside this checkout's tracked files. The v1.10.1 Linux x64
archive matched the pinned upstream SHA-256. Signature verification and arm64
runtime verification are NOT RUN. The existing binary was reused there;
no other scanner was fetched or installed.

## Real binary checks

- The unchanged upstream secret run succeeds on the small synthetic fixture.
- A minimal personal config loads without extension or filters. The uppercase
  form of the synthetic `truenas-example` value is found in run 2, despite
  starting with true; only rule/file/line are printed by the adapter.
- An empty rules config warns and both runs complete on a safe fixture.
- A complete synthetic sample passes `make check` with populated personal rules.
  A scratch copy of integer-total also passes, reusing the same binary. Its
  unborn commit-history lint is NOT RUN, as reported by the gate.
- A deliberately wrong expected version blocks both real scanner runs as NOT RUN.
- Target-local ignore metadata was shown to suppress a finding upstream; the
  personal adapter now refuses those files, covered by worktree/history tests.
- Both history runs execute. A synthetic value committed and then deleted
  is found in history, without printing the value or source line.

## Other validation

The offline suite passes all 104 tests. The full development `make check` also passes with
an explicitly labelled scanner double and synthetic empty rules; that proves
wiring only, not root secret detection. Offline tests cover rule escaping/boundaries, private paths, categories with
multiple values, local candidate acceptance/skipping, legacy conversion,
permissions, changed-file refusal, hidden-input fallback, scanner error/report
withholding, version selection and first-push hook behavior. No interactive
helper entry point is run; tests inject synthetic candidates and a temporary home.
The rule-removal and forbidden Git-config flag regressions are checked with
mutations and restored afterwards. Fixed-file bytes/modes and manifest inventory
are checked, including the example. The first-push hook blocks on the real
synthetic history finding, while an existing-branch hook runs the worktree gate.
The manifest is round-2i-v1: 37 files in the human-only documentation sample,
38 in the runnable sample and up to 39 in the tested adapter samples, before
Git metadata and ignored artifacts. Source checks do not establish live services.

The development real-scanner gate stops at deliberately missing synthetic rules;
its later stages are NOT RUN through that invocation. No failing hook is bypassed.
Full dependency OSV/CVE inventory, new binary reachability analysis, release
signature verification, real-owner patterns/history, hosted CI, real kickoff
timing, macOS and Windows are NOT RUN. v2 compatibility is source-based only;
no v2 release is downloaded or executed. Independent final-commit review follows
this implementation; author validation is not that review.
