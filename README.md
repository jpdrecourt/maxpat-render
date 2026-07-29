# maxpat-render

Render Max/MSP `.maxpat` / `.maxhelp` files to PNG images that a vision-capable
model can read. Built as a thin layer over
[py2max](https://github.com/shakfu/py2max) (MIT), which does the parsing, box
shapes, port geometry and patchline drawing. This package adds only what
machine reading needs and py2max lacks:

- **Box IDs** (`obj-23`) drawn small and violet above each box, linking the
  image to the JSON: orient in the picture, grep the exact wiring in the file.
- **Comment and message text wrapping** inside the box rect, using Arial glyph
  metrics so wrap points match the box heights Max computed. Without this,
  long comments run off the canvas and their content is lost.
- **Subpatchers rendered recursively** as separate images
  (`parent.maxpat.subname.png`), never inlined.
- **Automatic tiling** for dense patches: anything over `--tile-px` (default
  4000 px) rendered pixels gets a full overview plus overlapping full-zoom
  tiles (`name.tile-r0c1.png`), because a 190-box patch downsampled to fit one
  image is not readable.
- **PNG output** via resvg (`resvg_py` wheel, no native install needed) —
  Claude's file reader presents PNG visually but does not render SVG.
- **File content the JSON carries but upstream drops** (validated against
  real Max screen captures): segmented cord routing (`midpoints` — straight
  chords graze unrelated boxes and read as phantom connections),
  number/flonum boxes showing their saved initial value instead of the word
  "number", author-set box colors (`bgcolor`; `textcolor` only when it keeps
  contrast on this light canvas), and hidden boxes/cords drawn
  dashed-and-faint rather than invisible (Max hides them in locked view) or
  misleadingly solid. Cables are deliberately colored by *function only*
  (signal vs message): author cord colors are styling against the author's
  theme, not portable semantics.

What py2max already provided and is reused as-is: signal cables drawn thick
and amber vs thin grey message cables, green signal ports, message-box flag
shape, comment/UI/subpatcher fills, inlet/outlet anchor geometry.

## Install

```bash
git clone https://github.com/shakfu/py2max vendor/py2max
python -m venv .venv
.venv/Scripts/pip install -e vendor/py2max -e .
```

(`py2max` from PyPI also works if its version ships `Patcher.from_file` and
`py2max.export.svg`; the vendor clone pins what was tested.)

## Use

```bash
# one file
python -m maxpat_render thing.maxpat -o out

# batch a directory (.maxpat, .maxhelp, .amxd)
python -m maxpat_render "path/to/patchers" -o out

# options
--zoom 2.0          # raster scale; 2.0 makes 12px text legible to the Read tool
--no-ids            # omit obj-N labels
--no-subpatchers    # skip nested patchers
--svg               # keep intermediate SVG next to the PNG
--tile-px 4000      # tile threshold; 0 disables tiling
```

Exit code 0 = all inputs rendered; 1 = some failed (batch keeps going);
2 = no inputs found.

## Reading the output

- amber thick cables = signal (audio-rate, incl. multichannel); dark thin =
  message; the arrowhead sits at the destination inlet (an upward arrow is
  feedback)
- yellow box = comment; blue (with flag notch) = message box; green =
  embedded subpatcher; pink = wireless object (send/receive/pv — connectivity
  no cable shows)
- dashed faint = marked hidden in the file
- custom styling (author colors) is ignored entirely: color channels carry
  renderer semantics only; author styling remains extractable from the JSON
- violet `obj-N` above a box = its id in the file's JSON (`grep '"obj-N"'`)
- the title line is the source filename (plus `[p name] (obj-N)` for subpatchers,
  and tile coordinates when tiled)

## Limits

- **A correct render says nothing about whether the patch behaves correctly.**
  The image restores spatial grouping, flow direction and gestalt that the
  JSON hides; connectivity in dense patches is still authoritative only in the
  JSON. Verify wiring by id, in the file.
- Presentation mode is not rendered (patching view only).
- UI objects are drawn as py2max's affordances (dial, slider, toggle glyphs),
  not their real Max look; `bpatcher` contents (external files) are not
  resolved or rendered.
- Text width is estimated, not measured — wrap points can differ from Max by
  a word for non-Arial fonts or unusual sizes.
