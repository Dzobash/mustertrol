# mustertrol brand guide

How to use the mustertrol logo and colours. Files are in
[`docs/assets/brand/`](assets/brand/); the decision is
[ADR 0050](adr/0050-mustertrol-logo.md).

<p align="center"><img src="assets/brand/mustertrol-logo.svg" alt="mustertrol logo" height="72"></p>

## The idea

The mark is a **template drawn as an old blueprint**. *Muster* means pattern: a
grid of cells on Prussian-blue paper. Solid cells are the files every new
repository receives; dashed cells are the files written for that project. The
red-pencil ring with its centre cross is the AI interview that decides the rest.
It shares the rounded tile, the ring and the Space Grotesk wordmark with Apptrol,
in its own colours.

## Files

| File | Use it for |
|---|---|
| `mustertrol-logo.svg` | Logo (mark and wordmark) on light backgrounds |
| `mustertrol-logo-dark.svg` | Logo on dark backgrounds (light wordmark) |
| `mustertrol-wordmark.svg` / `-dark.svg` | The name alone (Ink / Cream), 2 units of air around the ink |
| `mustertrol-mark.svg` | The mark alone: avatar, icon, from 20 px up |
| `mustertrol-mark-16.svg` | The mark redrawn on a 16 × 16 pixel grid, for 16 px only |
| `png/mustertrol-{16…512}.png` | Raster mark: 16, 32, 48, 64, 128, 256, 512 px |
| `png/mustertrol-social-preview.png` | GitHub social preview, 1280 × 640 |
| `source/mustertrol-social-preview.svg` | Source of the social preview |

All SVGs are self-contained: no fonts (the wordmark is outlined), no scripts and
no metadata. The PNGs carry no text or Exif metadata (only the standard pixel-size
chunk); `make check` verifies both. The 16 px mark draws the ring as a 3 × 3
square outline.

To regenerate a PNG, export the SVG with Inkscape (`--export-png-compression=9`)
and run `make strip-metadata FILE=<png>` to remove Inkscape's software note. The
privacy check reads PNG bytes as text; if random compressed bytes happen to look
like an address (tier 3), export again with another compression level.

## Construction

Drawn on a 100 × 100 grid. Tile: inset 4, radius 14, with an inner border 3
units in (radius 11, stroke 1.2). Blueprint grid lines every 11 units from 15,
stroke 0.6, clipped to the tile. Cells 16 × 16, radius 2, at columns and rows
20, 42 and 64; the top-left cell is the ring (centre 28, 28, radius 8, stroke 4)
with a centre cross. Dashed cells are 13 × 13 outlines (stroke 2.2, dashes 3 and
2.4). The lockup follows Apptrol's: next to the 100-high mark the name is set at
94.33 px, so the lowercase letters are 46.6 high (half the mark) and centred on
its middle (baseline 72.92); the first letter starts 33 units after the tile; the
whole logo is 582.54 × 100. The 16 px mark uses 3 × 3 pixel cells, 1 px outlines and
no grid lines.

The wordmark is "mustertrol" in Space Grotesk at weight 600 (the variable font
`SpaceGrotesk[wght].ttf` 2.0.0; weight 600 has no file of its own), tracking −2 %,
converted to outlines with Inkscape (`--export-text-to-path`). Proof that weight
600 was used: at 100 px the name is 476.57 wide, strictly between weight 500
(475.33) and 700 (477.90). The font is not included; it
is licensed separately under the SIL Open Font License.

## Colour

| Name | Hex | Role |
|---|---|---|
| Prussian | `#1D4C8F` | Tile, social-preview paper |
| Blueprint line | `#EAF2FB` | Lines and cells in the mark |
| Ink | `#2A2A2E` | Wordmark on light backgrounds |
| Cream | `#EFE4CE` | Wordmark on dark backgrounds and on Prussian |
| Grid | `#4E78B5` | Fine grid lines only (decoration) |
| Red pencil | `#F27C68` | The ring: the single accent |

Contrast (WCAG 2): Ink on white 14.3 : 1; Cream on GitHub's dark background
15.0 : 1 and on Prussian 6.7 : 1; Blueprint line on Prussian 7.5 : 1; Red pencil on Prussian 3.2 : 1, which meets the 3 : 1 needed for a
graphic (it was lightened from the first sketch's `#E5574B`, 2.3 : 1). The grid
lines are decoration and need no contrast.

## Use and don't

- Leave clear space of a quarter of the mark's height around the logo.
- Below 20 px use the 16 px mark.
- Don't recolour, stretch or rotate the mark, move or add cells, or retype the
  wordmark. In running text the name is written in lower case: mustertrol.
