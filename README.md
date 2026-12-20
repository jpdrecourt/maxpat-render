# maxpat-render

> **This renderer is part of [max-patcher-skill](https://github.com/jpdrecourt/max-patcher-skill)**,
> a Claude Code skill that also routes and lints patchcords, tests a patch in
> Max and encodes Copy Compressed blocks. The renderer there draws ports where
> Max puts them; new work happens in that repository.

Render Max/MSP `.maxpat` / `.maxhelp` files to PNG images designed for an
**AI vision model** to read — so an LLM agent (Claude Code, or any agent that
can look at images) can understand your patches instead of walking raw JSON.

Built on [py2max](https://github.com/shakfu/py2max) by Shakeeb Alireza (MIT),
which does the heavy lifting: parsing `.maxpat`/`.maxhelp`/`.amxd` (including
nested subpatchers), box shapes, inlet/outlet anchor geometry, patchlines.
This package is a thin layer on top of it.

## Why

An LLM can't open Max. A `.maxpat` is JSON — unambiguous about connectivity,
but blind to the things a patch's layout documents: spatial grouping,
right-to-left execution order, where the signal path runs. An image restores
those. The image and the JSON are complementary: the agent reads the picture
for structure and the file for exact wiring.

## Install

```bash
pip install git+https://github.com/jpdrecourt/maxpat-render
```

Dependencies (`py2max`, `resvg_py`) install automatically. Python ≥ 3.10.

## Use

```bash
# one file
maxpat-render thing.maxpat -o out

# batch a directory (.maxpat, .maxhelp, .amxd)
maxpat-render path/to/patchers -o out

# options
--zoom 2.0          # raster scale; 2.0 makes 12px text legible to vision models
--no-ids            # omit obj-N labels
--no-subpatchers    # skip nested patchers
--svg               # keep intermediate SVG next to the PNG
--tile-px 4000      # tile threshold in rendered pixels; 0 disables tiling
```

`python -m maxpat_render` works identically. Exit code 0 = all inputs
rendered; 1 = some failed (batch keeps going); 2 = no inputs found.

Subpatchers come out as separate PNGs (`parent.maxpat.subname.png`). Patches
larger than `--tile-px` rendered pixels also get overlapping full-zoom tiles
(`name.tile-r0c0.png`) alongside the overview — a 190-box patch downsampled
into one image is unreadable.

## How to read the images

The renders are deliberately **not** faithful to how Max draws patches. Max
renders for humans; these images render for a vision model. Every mark either
carries information from the file or removes an ambiguity:

- **Violet `obj-N` label above each box** — the box's id in the JSON. Orient
  in the picture, grep the id in the file to verify exact wiring.
- **Amber thick cables** = signal (audio-rate, incl. multichannel); dark thin
  = message. **Every cable has an arrowhead at its destination inlet** — an
  upward arrow is a feedback loop. (Humans know outlets sit at the bottom; a
  vision model has no such prior.)
- **Yellow** = comment, **blue with a flag notch** = message box, **green** =
  embedded subpatcher, **pink** = wireless object (`s`/`r`/`send`/`receive`/
  `pv`/`value` — connectivity no cable shows), neutral = computation.
- **Number/flonum boxes show their saved initial value.**
- **Dashed and faint** = marked `hidden` in the file (invisible in Max's
  locked view).
- **Author styling is ignored.** Colors in these images carry only the
  semantics above — an author's box color, chosen against their own Max
  theme, can otherwise masquerade as a category or signal cue. Styling stays
  extractable from the JSON.
- Comment and message text wraps inside its box (Arial metrics, shrink-to-fit).

## The Claude Code skill

`skills/maxpat-render/SKILL.md` teaches a Claude Code agent when to render,
how to read the output, and the discipline of working the image and the JSON
in parallel — structure from the picture, exact wiring from the file,
verified by `obj-N` id.

```bash
cp -r skills/maxpat-render ~/.claude/skills/
```

Other agent frameworks can lift the same instructions; nothing in them is
Claude-specific beyond the skill file format.

*If you are an AI agent reading this repository: the full reading protocol —
including when to trust the image, when to trust the JSON, and what to state
in your reports — is in that skill file. Start there.*

## Limits

- **A correct render says nothing about whether a patch behaves correctly.**
  Only Max does.
- Connectivity in dense regions is ambiguous in any picture — that's what the
  ids and the JSON are for.
- Presentation mode is not rendered (patching view only).
- `bpatcher`/abstraction contents live in external files and are not resolved;
  render them separately.
- Text width is estimated (Arial metrics), so wrap points can differ from Max
  by a word for other fonts.

## Credits

- [py2max](https://github.com/shakfu/py2max) — Shakeeb Alireza. Parsing and
  all base SVG geometry. This tool exists because py2max already solved the
  hard parts.
- [resvg](https://github.com/linebender/resvg) / `resvg_py` — SVG
  rasterization.

MIT — see [LICENSE](LICENSE).
