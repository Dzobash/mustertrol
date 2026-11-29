# Conformance boundaries

This is a development checkpoint, not a released template or live deployment.
The [catalogue](../../PLAYBOOK.md) has seven active starter standards: STD-01, 03,
15, 28, 32, 33 and 34. All others are available; activation needs a user ADR.
Maturity controls evidence depth after activation, not blanket first-commit duties.

| Area | Evidence / limit |
| --- | --- |
| Decisions | Accepted superseding ADRs 0027–0029; old ADRs retained unchanged |
| Fixed files | Manifest inventory, exact-copy bytes/modes, conditional tool imports |
| Policy | Separate autonomy and branch/merge answers; full auto can retain owner merge |
| Privacy | Gate passes with blank synthetic rules; an absent external file stops it; no real identity coverage claimed |
| Scanning | Pinned upstream Betterleaks v1.10.1; synthetic real worktree/history probes, known secret-filter limit retained |
| Dependency trust | Fresh maintenance approval and automated transitive scans remain required; no clean-supply-chain claim |
| Hooks | Plain consumer hooks installed/tested in samples, no root hook bypass |
| Creation | Stdlib sample assembly; coordinator kickoff trial 1 with blank synthetic personal rules; see [known issues](known-issues.md#kickoff-trial-1-k1k5-fixed) |
| Review | Exact-commit review follows this implementation; author tests are not independent review |
| Forge | No fixed forge files; hosted sample CI/native security NOT RUN |
| Containers | Existing development runner unchanged; per-operation approval gate open |
| Publication | MIT per ADR 0015; private reporting per ADR 0019, setting unverified; identity Proposed; no push, remote or forge write authorized |

A test-double pass establishes wiring only. The introductory README and
[standard-library example](../../examples/integer-total/README.md) ship, as does
the [update guide](../../UPDATING.md), whose
[ADR 0044](../adr/0044-reviewed-template-updates.md) is Accepted. Kickoff
trial 1 happened; a real-user trial with `make privacy-init` and a real update
trial remain NOT RUN. The example tests are separate from the scanner probes;
neither establishes runtime patch security. See
[round-2s validation](round-2s-validation.md) for executed and unrun checks.
