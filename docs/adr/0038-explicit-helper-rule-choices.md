# 0038: Choose personal values or blank rules inside the helper

Status: Accepted (owner, 2026-11-28)
Amends: 0036

## Context

The owner used the helper and found no clear way to go without personal checks,
and no notice that a second run retained existing values. This extends ADR 0036's
interview choices; visible input, private terminals and user-only access remain.
ADR 0034's missing-file refusal, separate scans and storage safeguards remain.

## Decision

Keep this choice inside `make privacy-init`, without a new kickoff question or
project answer. With no file, offer add, a confirmed blank file, or quit. Explain
that blank rules leave names and similar identifiers unchecked, including before
public pushes; secret and infrastructure checks remain. Declining the blank-save
confirmation returns to the menu. An existing blank file can be kept or filled.

For existing values, display category counts only, then offer keep/add, start
new or quit. Repeated values are stored once. Start new builds an empty draft;
only the final confirmation replaces the file, naming the old rule count.
A non-yes answer, quit or interruption leaves the existing file unchanged.
Legacy conversion keeps its explicit question before these choices.

Blank rules warn on every worktree and history scan and name `make privacy-init`
as the remedy. Missing rules still stop as NOT RUN. Atomic saves, race checks,
private modes and refusal diagnostics remain. Agents use only temporary synthetic
fixtures and injected candidates/answers; they never call the real local source.

## Options and costs

1. Chosen: explicit helper choices. No new dependency, service fee or kickoff
   answer; a few more prompts make retention and loss of personal checks clear.
   Exit costs a reviewed helper/guide change.
2. Add another kickoff answer. Records the preference per repository but adds
   interview and answer-schema work for an external user-managed file; rejected.
3. Keep implicit append and require nonblank rules. Fewer prompts but obscures
   existing values and gives no clear opt-out; rejected by the owner.

## Consequences

A blank file is an explicit opt-out, not detection evidence. It can be filled
later by the user. Guides explain both routes; the missing-file gate is not
weakened. Independent review of the final implementation remains required.
