---
name: maxpat-render
description: Read Max/MSP patches (.maxpat/.maxhelp/.amxd) by rendering them to PNG images and viewing them, instead of walking raw JSON. Use whenever a Max patch must be understood, reviewed, or explained. Renders box IDs on the image so wiring can be verified by grep in the JSON.
---

# Reading Max/MSP patches via rendered PNGs

You cannot open Max. A `.maxpat` is JSON: unambiguous about connectivity but
blind to spatial grouping, right-to-left execution order, and gestalt — which
is exactly what the patch's layout documents.

**Work both representations in parallel, not image-then-maybe-JSON.** Render
the PNG *and* keep the JSON open in the same pass. The image is the map:
regions, box categories, flow direction, what belongs together. The JSON is
the wiring list: exact source/destination ports, object arguments, saved
values, attributes. Every claim about *connections or parameters* comes from
the JSON (located via the obj-N id seen in the image); every claim about
*structure or intent* comes from the image. Neither substitutes for the other.

## Render

```
maxpat-render <file-or-dir> -o <outdir>
```

(Installed with the package: `pip install git+https://github.com/jpdrecourt/maxpat-render`.
`python -m maxpat_render` works too.)

- Accepts `.maxpat`, `.maxhelp`, `.rbnopat`, `.amxd`, or a directory (batch).
- Subpatchers come out as separate PNGs (`parent.maxpat.subname.png`) — read
  them too; do not assume a `p` box is trivial.
- Dense patches (> 4000 rendered px) additionally produce overlapping tiles
  (`name.tile-r0c0.png`): read the un-tiled overview first for gestalt, then
  the tiles for text.
- Options: `--zoom` (default 2.0), `--no-ids`, `--no-subpatchers`, `--svg`,
  `--tile-px 0` to disable tiling.

## Read the image

- **Violet `obj-N` label above each box = its id in the JSON.** This is the
  bridge between representations: orient in the picture, then grep the id in
  the file to verify exact inlet/outlet wiring before making any claim about
  connections in a dense region. Lines crossing near boxes are ambiguous in
  any picture; the JSON is authoritative for connectivity.
- Amber thick cables = signal (audio-rate, incl. multichannel). Dark thin =
  message. Every cable has an arrowhead at its destination inlet — an upward
  arrow is a feedback loop; notice those.
- Yellow = comment (prose). Blue with a flag notch = message box (data).
  Green = embedded subpatcher (go read its own PNG). Pink = wireless object
  (s/r/send/receive/pv/value — connectivity no cable shows; pair them up by
  name). Dial/slider/toggle/button draw as schematic glyphs.
- Number/flonum boxes show their saved initial value. All author styling is
  ignored in the image (extract it from the JSON if it looks informative) —
  color channels carry renderer semantics only, and meaning like "this is
  the feedback path" comes from your analysis, never from decoration.
- Dashed faint cables/boxes = marked `hidden` in the file (invisible in Max's
  locked view; the author considered them plumbing, not interface).
- Max executes outlets right-to-left; horizontal position encodes order — read
  fan-outs accordingly.

## JSON side (for verification)

Root: `patcher` → `boxes[].box` (`id`, `maxclass`, `text`, `numinlets`,
`numoutlets`, `patching_rect` [x,y,w,h], `outlettype` — `""` message,
`"signal"`/`"multichannelsignal"` audio) and `lines[].patchline`
(`source: [id, outlet]`, `destination: [id, inlet]`).

## Limits — state them when reporting

- A correct render says nothing about whether the patch *behaves* correctly;
  a pass in Max owns correctness.
- Presentation mode is not rendered (patching view only); a box may carry a
  `presentation_rect` worth mentioning.
- `bpatcher` / abstraction contents live in external files — find and render
  those separately (Max search path, e.g. a package's `patchers/` dir).
