# Conformance boundaries

This page describes the development repository and the consumer sample.
The [catalogue](../../PLAYBOOK.md) has seven active starter standards: STD-01, 03,
15, 28, 32, 33 and 34. All others are available; activation needs a user ADR.
Maturity controls evidence depth after activation, not blanket first-commit duties.

| Area | Evidence / limit |
| --- | --- |
| Decisions | Accepted superseding ADRs 0027–0029. Older decision bodies are retained. |
| Fixed files | Manifest inventory, exact-copy bytes/modes, conditional tool imports |
| Policy | Separate autonomy and branch/merge answers; full auto can retain owner merge |
| Privacy | The recorded CI run uses blank synthetic rules. A missing external file stops the gate. Real identity coverage requires the owner's local rules. |
| Scanning | Pinned upstream Betterleaks v1.10.1; synthetic real worktree/history probes, known secret-filter limit retained |
| Dependency trust | Fresh maintenance approval and automated transitive scans remain required; no clean-supply-chain claim |
| Hooks | Plain consumer hooks installed/tested in samples, no root hook bypass |
| Creation | Stdlib sample assembly; coordinator kickoff trial 1 with blank synthetic personal rules; see [history index](history-index.md#facts-that-left-known-issues) and [known issues](known-issues.md) |
| Review | Every push requires independent local review of the exact commit |
| Forge | The public GitHub repository runs `make check` with an empty personal-pattern file. CodeQL, Dependabot, secret scanning and push protection are enabled. Consumers tailor their own forge configuration. Hosted CI and native security for the integer-total sample are NOT RUN. See [ADR 0053](../adr/0053-github-ci-and-native-security.md). |
| Containers | Existing development runner unchanged; per-operation approval gate open |
| Publication | The MIT-licensed source (ADR 0015) has been public since 2026-12-01. There are no tagged releases as of 2026-12-02. Private reporting is enabled (ADR 0019). The owner accepted the logo and wordmark in [ADR 0050](../adr/0050-mustertrol-logo.md). New pushes, releases and other forge writes require owner authorization. |

A test-double pass establishes wiring only. The introductory README and
[standard-library example](../../examples/integer-total/README.md) ship, as does
the [update guide](../../UPDATING.md), whose
[ADR 0044](../adr/0044-reviewed-template-updates.md) is Accepted. The
[round-2s validation](round-2s-validation.md) records a real-user trial with
`make privacy-init` and a real consumer update trial as NOT RUN. The example
tests cover behavior on the recorded runtime. Scanner probes cover synthetic
fixtures. Runtime patch security requires separate evidence.
