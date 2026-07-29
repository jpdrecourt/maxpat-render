# Build report — maxpat renderer (2026-07-29)

## What already existed, and was therefore not built

py2max (v0.4.1, vendor clone) covers far more than the build prompt hoped:
`Patcher.from_file()` loads `.maxpat`/`.maxhelp`/`.amxd` faithfully including
nested subpatchers as full `Patcher` objects, and its `export/svg.py` already
draws box shapes with correct inlet/outlet anchor geometry, message-box flag
notches, comment/UI/subpatcher fills, UI glyphs (toggle, button, dial, slider,
number), **signal cables thick and amber vs message cables thin and grey**,
and signal-vs-message port coloring. None of that was written here. Requirement
6 (signal/message distinction) and most of requirements 1–3 came for free.

Not usable: cairosvg (no cairo DLL on this Windows machine). `resvg_py`
(self-contained Rust wheel) is the rasterizer.

## What was built and why (~300 lines, `maxpat_render/`)

py2max's exporter fell short of the kill criterion in exactly the places the
prompt predicted, so the wrapper adds only those:

1. **Box IDs** — violet `obj-N` labels above each box with a canvas-colored
   halo (collisions between labels of tightly packed boxes stay legible).
   py2max had nothing; this is the image↔JSON bridge.
2. **Comment/message text wrapping** — upstream draws one `<text>` line, so
   long comments ran off the canvas and their content was simply lost. Wrapping
   uses per-glyph Arial advance widths (uniform averages mis-wrapped short
   words), line height 1.18 to match Max, and a shrink-to-fit fallback (floor
   8px) that guarantees a comment never spills onto the box below it.
3. **Subpatcher recursion** — each embedded `patcher` becomes its own PNG
   (`parent.maxpat.subname.png`), titled with the parent chain and box id.
4. **Tiling** — patches over `--tile-px` (default 4000) rendered pixels get an
   overview plus overlapping full-zoom tiles; a 189-box patch downsampled into
   one image loses its text.
5. **CLI/batch/PNG** — `python -m maxpat_render <file-or-dir>`, resvg at
   zoom 2, exit codes for batch use.

Also delivered: user-level skill `maxpat-render` (~/.claude/skills/) so any
future session reads Max patches through images instead of walking JSON, and
a project memory entry.

## Acceptance test result (quoted in full)

Rendered `nwl.fishymetro.maxhelp`, read the PNG alone, no JSON consulted:

> This is the help patch for **nwl.fishymetro**, "a metronome alternating
> between two time intervals, based on the Poisson distribution to decide the
> number of events for each time interval, with an interval randomizing
> parameter." Two number boxes feed `lambda1 $1` (obj-26) and `lambda2 $1`
> (obj-9) messages — the average number of events for interval1 and interval2
> (defaults 3 and 2). A flonum feeds `factor $1` (obj-17), the multiplying
> factor for interval2's time (default 4). A toggle (obj-8) starts the
> metronome; a number box (obj-10) sets the main time interval (default
> 500 ms, also settable as parameter); a flonum (obj-14) sets randomness as a
> fraction of the main interval; a `reset` message (obj-33) resets the event
> counter. All of these feed the central `nwl.fishymetro` abstraction (obj-7).
> Its output goes through `+ 1` (obj-39) into `gate 2` (obj-38), which routes
> bangs to two buttons labeled interval1 (obj-27) and interval2 (obj-28),
> triggering `nwl.beep~ 0.5` and `nwl.baap~ 0.5`. In parallel, the main
> interval value times `t b f` → `*` (obj-16) drives a plain `metro` (obj-12)
> and a button into `nwl.boop~ 0.7` — "regular beat based on interval1" for
> comparison. All three sound generators' signal outlets (thick amber cables)
> feed `ezdac~` (obj-6, "Turn on Audio"). A limerick comment credits chatGPT,
> 2024.

Accurate and complete against the file; the tool passes.

## Test results

- 18/18 Noise Wrangler patchers + 1 extracted subpatcher render, exit 0.
- Sonnet spot-check of all 19 PNGs found 4 defects: 3 were wrap overflow /
  id collisions (fixed — line height, shrink-to-fit, halo; re-verified
  visually), 1 was a comment genuinely covering another box **in the file
  itself** — Max draws the same occlusion; the hidden box's id label remains
  visible. Not a renderer defect.
- Stress test `MIDItoSamplerDials.maxpat` (189 boxes, 7280 lines): completes
  in seconds; overview shows the three functional regions; text and ids fully
  legible on the 2 auto-generated tiles.

## The stated limit

**A correct render says nothing about whether a patch behaves correctly.**
The image restores layout, grouping, and flow — the things JSON hides. It does
not verify behaviour, and in dense regions crossing lines are ambiguous in any
picture: connectivity claims must be verified in the JSON by box id. JP's Max
pass owns correctness.

## Unvalidated / next

- **Fidelity vs real Max is unvalidated** — no ground-truth screen capture was
  in the directory at build time. When JP supplies one, compare side by side.
- `.amxd` accepted by the CLI but untested; `bpatcher` contents (external
  files) are not resolved — a future improvement could search the Max package
  path and render the referenced abstraction.
- Wrap points can differ from Max by a word for non-Arial fonts.
- Upstream contribution candidates (issue/PR to py2max): id labels flag,
  comment wrapping, no ports on comments. The tiling and recursion layers are
  wrapper-shaped and can stay here.
