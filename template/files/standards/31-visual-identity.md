# STD-31: Visual identity

## Purpose

Make optional identity assets reproducible and accessible.

## Levels

Starter status: **available**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Ask now/later/never for a public face; do not generate a brand without exploration and an owner ADR.
- **Later readiness:** 2: brand guide, grid, semantic palette, measured WCAG ratios, licensed typeface, clear space/minimum size/donts; self-contained outlined SVG, fixed PNGs, 16 px drawing and social preview. 3: verify consistent use.

## Applies to

Any profile with a public face can opt in; other repos record never/later.

## How checked

Human direction/ADR review at L1; SVG safety/source-vs-PNG/contrast/font-licence checks in the optional module (not yet implemented).

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-31, scope,
reason, owner role, compensating control, review date and re-entry condition.
Non-applicability needs an ADR too. A pattern example is not an exemption.
