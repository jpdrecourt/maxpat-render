# maxpat-render

Render Max/MSP `.maxpat` / `.maxhelp` files to PNG images designed for an
**AI vision model** to read — so an LLM agent (Claude Code, or any agent that
can look at images) can understand your patches instead of walking raw JSON.

Built on [py2max](https://github.com/shakfu/py2max) by Shakeeb Alireza (MIT),
which does the heavy lifting: parsing `.maxpat`/`.maxhelp`/`.amxd` (including
nested subpatchers), box shapes, inlet/outlet anchor geometry, patchlines,
and signal-vs-message distinction. This package is a thin layer on top of it.

## Why

An LLM can't open Max. A `.maxpat` is JSON — unambiguous about connectivity,
but blind to the things a patch's layout documents: spatial grouping,
right-to-left execution order, where the signal path runs. An image restores
those. The image and the JSON are complementary: the agent reads the picture
for structure and the file for exact wiring.

The renders are deliberately **not** faithful to how Max draws patches. Max
renders for humans; these images render for a vision model, and every choice
follows one criterion — add information from the file, or remove ambiguity
for the reader:

- **Box IDs** (`obj-23`) drawn small and violet above each box: see it in the
  picture, grep it in the JSON. The bridge between the two representations.
- **Arrowheads at every cable's destination.** Max needs no arrows — humans
  know outlets sit at the bottom. A vision model has no such prior, so
  without arrows a feedback cable is indistinguishable from a forward one.
  An upward arrow *is* a feedback loop.
- **Wireless objects tinted pink** (`s`/`r`/`send`/`receive`/`pv`/`value`):
  the one kind of connectivity no cable shows, made pre-attentive.
- **Categorical fills**: yellow = comment, blue = message box, green =
  embedded subpatcher, neutral = computation. Hue survives downsampling;
  Max's subtle grey deltas don't.
- **Custom styling is ignored.** Author colors are relative to the author's
  Max theme and can actively mislead (an orange number box reads as a false
  audio cue against signal-amber cables). Color channels carry renderer
  semantics only; styling stays extractable from the JSON.
- **Comment/message text wrapped** with Arial glyph metrics (py2max draws one
  line; long comments would run off the canvas and lose their content), with
  shrink-to-fit so text never spills onto the box below.
- **Number/flonum boxes show their saved initial value** instead of the word
  "number".
- **Hidden boxes/cords drawn dashed-and-faint** rather than invisible (as
  Max's locked view) or misleadingly solid.
- **Subpatchers rendered recursively** as separate images, never inlined.
- **Automatic tiling** for dense patches (a 190-box patch downsampled into
  one image is unreadable): full overview for gestalt plus overlapping
  full-zoom tiles for text.
- **PNG output** (via [resvg](https://github.com/linebender/resvg) through the
  self-contained `resvg_py` wheel) because agent file readers typically
  present PNG visually but do not render SVG.

This scheme was A/B-tested adversarially — a second agent instance blind-read
factory help patches under both the old and new encodings and reported which
questions (signal flow, feedback, message-vs-object, wireless pairs) each one
answered faster or failed.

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

## The Claude Code skill

`skills/maxpat-render/SKILL.md` teaches a Claude Code agent when to render,
how to read the output (what each color means, why an upward arrow matters),
and the discipline of working the image and the JSON in parallel — structure
from the picture, exact wiring from the file, always verified by `obj-N` id.

```bash
cp -r skills/maxpat-render ~/.claude/skills/
```

Other agent frameworks can lift the same instructions; nothing in them is
Claude-specific beyond the skill file format.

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
- Development history, including the original build prompt and validation
  report, is in [BUILD-PROMPT.md](BUILD-PROMPT.md) and [REPORT.md](REPORT.md).

MIT — see [LICENSE](LICENSE).
