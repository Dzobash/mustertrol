# 0036: Show privacy values in a user-only terminal interview

Status: Accepted (owner, 2026-11-28)

## Context

Round-2i review L2 found that invisible typing and undisplayed local offers
make mistakes hard to detect. The owner chose visible input in round 2j,
replacing the helper's hidden-input convention. This does not change scanner
output: findings still show only rule ID, file and line.

## Decision

Use normal visible terminal input and show each offered local value in its
question. Start with a notice and wait for Enter: run once in a private place,
not during screen sharing or recording and not where others see the screen.
Require both input and output to be real terminals before any interview, local
offer or personal-file access. The closing summary keeps categories and counts.
Agents never run the helper on real data. Synthetic tests inject their answers.

## Options and costs

1. Chosen: visible input and offers with a terminal-only notice. No service
   fees or new dependency, and typing errors are visible. The user must find a
   private setting. Exit is an input/prompt change with review.
2. Hidden input with character counts. Less visible disclosure, but still
   conceals spelling mistakes and local offers; rejected by the owner.
3. A visible/hidden choice at startup. More flexibility but another question
   and two behaviors to maintain; the owner chose one visible route.

## Consequences

A terminal can still be observed or recorded; the user follows the notice.
Pipes and redirected output are refused before values appear. No values go
into command arguments, committed examples or summary output. Rule storage,
private permissions, conversion confirmation and save-race checks remain.
Interactive entry-point use with a person is NOT RUN by the builder; tests use
synthetic values and simulated terminal flags rather than real personal data.
