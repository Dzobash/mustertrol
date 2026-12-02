# 0024: Apply the owner's post-review process decisions

Status: Accepted
Supersedes: 0003
Superseded-by: 0029

## Context

The owner resolved round-2 review choices after ADRs 0003, 0007 and 0008.

## Decision

Supersede ADR 0003's pre-commit framework with plain shell Git hooks installed
by make setup using core.hooksPath. Hooks invoke make check and the shared
commit-message checker. No Copier or pre-commit installs through mise.
The owner's round-2b instruction to implement tier 3 and the AI data allowlist
confirms ADRs 0007 and 0008; earlier Recommended labels are superseded.
Design material remains excluded; the status document is a temporary build log
to remove before v1 and must never be rendered into consumer repositories.

## Rejected options

Host Python hook environments; treating earlier recommendation labels as an
unresolved question after the owner's explicit implementation instruction.

## Consequences

The new hook and toolchain implementation is step 2. Until then old configuration
is legacy, not evidence the new control ran. Licence and logo remain Proposed.
