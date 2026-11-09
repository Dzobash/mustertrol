# Repository layout

## When to use

A single product has one lifecycle.

## Approach

Use core + one output-based profile + optional stacks. Link related repositories; keep operational docs next to relevant changes.

## When not to use

Do not split into multiple repos merely because directories differ. Split when ownership/release/security boundaries differ.

## Cost

One repo is cheap to coordinate; multiple repos add version and cross-change cost.

## Exit cost

Start one repo per lifecycle; splitting later costs history/navigation and pipeline coordination.

## Limits

A website repo and an infrastructure repo are possibilities, not a selected topology.

This is an option. The owner selects it only through an ADR.
