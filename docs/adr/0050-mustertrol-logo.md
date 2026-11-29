# 0050: A blueprint pattern-grid logo for mustertrol

Status: Accepted (owner, 2026-11-29)

## Context

mustertrol is about to be published on GitHub. [ADR 0014](0014-visual-identity.md)
offers visual identity as an optional module and did not design a mustertrol
logo; it calls the "-trol" family optional. The owner's other project, Apptrol,
has a rounded tile mark, a single accent ring and a Space Grotesk wordmark.

## Decision

Use a pattern-grid mark drawn as an old blueprint: Prussian-blue tile with a
fine grid, solid cells for fixed files, dashed cells for tailored files, and a
red-pencil ring for the interview. The wordmark is "mustertrol" in Space
Grotesk weight 600, tracking −2 %, outlined, in Ink on light and Cream on dark
backgrounds, set at 94.33 px next to the mark (the owner's wordmark method). The lockup follows Apptrol's
proportions. Details, files and colours are in the [brand guide](../brand.md).
The ring colour was lightened to `#F27C68` so it reaches 3 : 1 on the tile.

## Options considered

The owner chose among: a document page with a seal, and form fields based on
Apptrol's faders (rejected in favour of the pattern grid); fifteen flat colour
palettes for the grid; and four blueprint variants (classic, red pencil, faded,
whiteprint). Chosen: blueprint with red pencil.

## Consequences

No font file or font licence is added; the outlined paths need none. The SVGs
and PNGs carry no metadata and pass `make check`. The social preview has to be
uploaded once in the GitHub repository settings. Supersedes only ADR 0014's
sentence that no mustertrol logo is designed.
