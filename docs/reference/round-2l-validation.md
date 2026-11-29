# Round-2l validation

Builder: GPT-6.1-Sol (OpenAI), 2026-11-28. Base: `bd87c78`.
Branch: `feat/round-2l-helper-choices`. Each step has its own Conventional Commit
with the model trailer. Independent review of the final commit follows.

## Steps and evidence

1. `9b3a70c`: missing-file menu and an explicit, safe blank-file confirmation.
   Decline returns to the menu; quit and interrupted confirmation create nothing.
2. `fbeceb6`: existing category counts, keep/add with duplicate elimination,
   start-new draft and counted final replacement confirmation. Negative answers,
   quit and EOF/keyboard interruption preserve old bytes and mode. Legacy
   conversion is asked first. Existing blank files can be kept or filled.
3. `1a0630c`: common blank warning with the remedy on every worktree/history run.
   Missing rules retain the exact NOT RUN refusal, before either scanner runs.
4. `8b402c9`: kickoff, copied guides and ADR 0038 explain the choices. No new
   kickoff question or answer key. Template version is `round-2l-v1`; the copied
   AGENTS file has 137 lines. Fixed sample files retain template bytes and modes.
5. N1 tests name both ignore files literally. N2 covers Git-ignored repository-root
   files excluded from the worktree snapshot and the scanner working directory.
   N3 supplies finite answers. Consecutive personal-config blocks are merged.
   The [dated correction](round-2k-validation.md#correction-2026-11-28-round-2l-n3)
   states why round 2k's C1 removal-check claim was inaccurate.

All 131 offline tests pass. Full development `make check` passes with an explicit
scanner double, including synthetic assembly checks, fixed bytes/modes, catalogue,
instruction drift, history subjects and tests. This proves gate wiring, not real
detection. Development `make check` with a deliberately missing synthetic file
stops at `tier 2 NOT RUN`; its scanner and subsequent stages are NOT RUN through
that invocation. No installed hook was bypassed.

Ten in-memory safeguard removals were caught: blank confirmation, final replacement
confirmation, writes on quit/interruption, each literal ignore name, repository-root
and scanner-cwd preflights, C1 controls and pre-offer validation. The ignore and
control mutations produce assertion failures without test errors; finite C1
responses finish inside a 15-second subprocess deadline. Source files are not
modified by these probes.

The existing round-2i Betterleaks v1.10.1 binary was reused in a synthetic scratch
sample. Blank rules pass `make check` and `make history-scan` twice each, always
printing the exact warning below. Missing rules refuse both targets. Each literal
ignore filename, excluded by Git ignore rules, still refuses personal-rule entries
in both targets, reporting the basename and line only. No binary was downloaded.
The scanner command regression still forbids `--trust-local-git-config`.

Only temporary synthetic rules, homes, candidates and answers were used. Every
helper test guards the real local-value source against accidental calls. The real
personal-pattern file was never created, opened, filled or converted. No download,
host install, container operation, remote, push or forge write ran. Design material,
container runner and audit files are unchanged.

NOT RUN: a person using the helper, real-owner rules or scans, full development
scans with the real binary, signature/archive re-verification, arm64, v2, complete
dependency inventory/reachability, external links/anchors, full Python style lint,
hosted CI/enforcement, measured real kickoff, macOS, Windows, live deployment and
restore. Independent review is not an author check.

## Exact prompts

The existing private-terminal notice and Enter pause precede these menus. Choices
are case-insensitive; only `y` confirms a save. Unrecognized menu choices repeat.
With no file:

```text
No personal rules file yet.
[a] Add personal values now
[b] Go without: save a blank file
[q] Quit
Choice [a/b/q]:
```

After `b`:

```text
Going without means:
- Your name, e-mail address, user name, host names and similar values
  are NOT checked before commits and pushes.
- If one of them ends up in a file, nothing warns you. Once it is pushed
  to a public repository, it cannot be taken back.
- Still checked: passwords and tokens, and addresses of your own systems.
You can add values at any time with: make privacy-init

Save a blank file and go without? [y/N]
```

For existing nonblank rules, category counts appear under
`Existing personal rules by category:`, then:

```text
[k] Keep these and add more
[n] Start new (the existing rules are replaced when you save)
[q] Quit without changes
Choice [k/n/q]:
```

For an existing blank file:

```text
Personal rules file exists, but has no values yet.
[a] Add personal values now
[b] Keep it blank
[q] Quit without changes
Choice [a/b/q]:
```

Final confirmation for start-new uses the actual old rule count in place of `N`:

```text
Save these rules and replace N existing rules? [y/N]
```

The other final confirmation remains `Save these rules? [y/N]`. Legacy conversion
still asks `Convert the legacy literal file to rules? [y/N]` first. Local offers
still ask `Offer locally available values on screen? [y/N]`; synthetic candidates
and category input questions remain covered by injected-answer tests. Input prompts
have a trailing space after the shown text; displayed menu lines do not.

The exact shared warning is:

```text
WARNING: Personal data is not checked: the rules file is blank. Run make privacy-init to add values.
```
