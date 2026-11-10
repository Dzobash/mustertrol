# Check inventory

`make check` runs `tools/check.py` without downloads or source mutations. This
checkout uses Python 3.11+ standard library, git, make and the Betterleaks pin
in `tools/scanner-pin.json`. [ADR 0031](../adr/0031-betterleaks-new-maintenance-flag.md)
records the accepted detection limit. No host installs.

| Check | Evidence / boundary |
| --- | --- |
| Formatting, links, conflicts | Final newlines, whitespace, local target existence, conflict markers |
| Instruction drift | Import-only tool files, memory defaults |
| Privacy tiers 2/3 | External literal file; missing fails; unfilled warns; tier-3 heuristics |
| Secrets | Exact Betterleaks version; worktree scan, not history |
| History | Conventional Commit subjects |
| Catalogue | Metadata/document consistency and generated view; exactly seven active starters |
| Manifest samples | Stdlib assembly, bytes/modes, conditional adapters; each sample make check |
| Unit regressions | Privacy, policy, assembly, instructions, catalogue, withdrawal and fake-engine boundaries |

Order matters: the actual gate stops at missing external patterns. Secret scan,
history, catalogue, samples and unit tests behind that refusal are NOT RUN
through the gate. They may be executed separately with results labelled as
such. The sample driver uses only its own temporary external pattern files.
An unavailable scanner makes every real sample gate fail as NOT RUN. Scanner
doubles in unit tests check wiring only; they are never secret-scan evidence.

`make test` runs unit tests separately. If the system temporary folder lies in
a Git repository, choose a disposable TMPDIR outside every repository; do not
weaken the scanner's boundary. No genuine patterns belong in fixtures or logs.

External URLs/anchors, full Python lint, history secrets, dependency licence and
vulnerability scans, real forge CI/enforcement, deployments/restores and live
container checks are NOT RUN in this round. Linux only; macOS untested,
Windows unsupported. Higher-maturity gates fail closed as unimplemented.
Consumer hook installation is tested only in disposable local samples.
