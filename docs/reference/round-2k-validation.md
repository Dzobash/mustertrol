# Round-2k validation

Builder: GPT-6.1-Sol (OpenAI), 2026-11-28. Base: `34a6a65`.
Only temporary synthetic rules and repository fixtures were used. The real
personal-pattern file was never created, opened, filled or converted. The
helper's real local-value source was never called, including in tests;
providers are injected and guarded against accidental use.
No artifact download, host install, container operation, push or forge write ran.

## M1: Direct history and personal ignore entries

The existing round-2i v1.10.1 binary was reused in scratch repositories.
Version selection is checked; archive/signature re-verification and arm64
execution are NOT RUN. Upstream tagged parser/discovery code was read as source
text; no executable artifact was fetched.

Source inspection and real probes confirmed fingerprint matching includes the
rule ID. Three-field global fingerprints also apply during history scans.
Both secret and personal direct runs find commits reachable only through
uploadpack-hidden refs or another worktree's detached HEAD. No mirror is made.

Real tests cover both ignore filenames, secret-only entries that allow the
check to pass, values inside ignore-file contents, and worktree/history matches
with another rule on the same file and line. Personal-rule entries refuse both
modes with only basename/physical line in the fixed error. Tests additionally
cover ambiguous formats, comments, a personal-looking filename for a secret
rule, unsafe file types, unreadable files and invalid UTF-8. Both names are
checked even when upstream would prefer one. No entry contents are printed.

## M2: Controls and synthetic local offers

C0, DEL and C1 controls are rejected for offered and typed values. Tests check
that a local offer is never passed to the question function after a control
is detected, and no invalid rule is added. Reverting C1 validation and removing
the pre-offer check each fail their regression. Helper tests inject synthetic
providers; the old test that invoked the real provider was replaced.
An interactive terminal interview with a person is NOT RUN.

## M3: Hook results

The pre-push hook and make history-scan share one routine. Subprocess tests run
the actual hook with a scanner double and with no scanner: findings report FAIL,
missing capability reports NOT RUN, and neither proceeds to make check. The
make-check sentinel is separately verified to work. The reused real binary
also produces FAIL through the hook for the synthetic hidden-history finding;
an isolated PATH produces NOT RUN without a contradictory FAIL footer.

## M4 and gates

The unused personal worktree branch and dispatch wrapper were removed; directory
and history scans use one execution function. The distributable worktree
snapshot remains, and the secret scanner's behavior and pin are unchanged.

The offline suite (121 tests) and full development gate with an explicit
scanner double pass. Double results prove wiring only; real detection evidence belongs to
scratch copies. The development real-scanner invocation stops at deliberately
missing synthetic rules; later stages are NOT RUN through that invocation.
No installed hook was bypassed. Example fixed bytes/modes and manifest inventory
are verified; template version is round-2k-v1, with unchanged 37–39 sample counts.
Design, container runner and audit files are unchanged.

Real-owner scans, complete dependency inventory/reachability analysis, signature
verification, arm64, v2, full Python style lint, external links/anchors, hosted CI,
measured real kickoff, macOS, Windows, live deployment and restore are NOT RUN.
Independent final-commit review follows; author checks are not that review.

Tool-file diff against the base: canonical Python tools add 63 lines and remove
55; the three synchronized trees add 189 and remove 165. Starter text adds
one comment per tree (three lines). These are Git diff line counts, including
comments and whitespace, not a claim about executable statement counts.

### Correction, 2026-11-28 (round 2l, N3)

The M2 sentence claiming that reverting C1 validation fails its regression was
not established for the round-2k test: the typed-value stand-in could return the
same invalid value forever, so the revert could hang instead. The pre-offer
check was separately exercised. Round 2l replaces repeated answers with finite
synthetic responses. An in-memory C1 revert now terminates with assertion
failures and no test errors, inside a 15-second subprocess deadline. Removing
the pre-offer check also fails promptly. This corrects the earlier validation
claim; the production C0/DEL/C1 checks themselves were retained.
