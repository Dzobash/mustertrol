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
| Privacy | Regression fixtures; actual gate stops at absent external file |
| Scanning | Pinned upstream Betterleaks v1.10.1; synthetic real worktree/history probes, known secret-filter limit retained |
| Dependency trust | Fresh maintenance approval and automated transitive scans remain required; no clean-supply-chain claim |
| Hooks | Plain consumer hooks installed/tested in samples, no root hook bypass |
| Creation | Stdlib sample assembly; tailored docs/content checks are synthetic, not real-project trials |
| Review | Exact-commit review follows this implementation; author tests are not independent review |
| Forge | No fixed forge files; hosted sample CI/native security NOT RUN |
| Containers | Existing development runner unchanged; per-operation approval gate open |
| Publication | Licence/contact/identity Proposed; no push, remote or forge write authorized |

A test-double pass establishes wiring only. The introductory README and
[standard-library example](../../examples/integer-total/README.md) ship; an update
guide and measured real-project kickoffs remain deferred. The example tests
are separate from the scanner probes; neither establishes runtime patch security.
See [round-2i validation](round-2i-validation.md) for executed and unrun checks.
