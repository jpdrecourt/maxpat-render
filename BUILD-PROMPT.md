# Build prompt — maxpat renderer

Paste the section below into a fresh session in this directory. Everything above the
line is for JP; everything below is the prompt.

**Why this exists:** Claude cannot open Max. Reading a `.maxpat` today means walking
JSON, which is slow and loses all spatial meaning. An image Claude can *see* would
speed up reading existing patches and make it possible to draft help patches with
legible layouts rather than merely valid ones. It does not verify behaviour — a patch
can render perfectly and not work — so JP's Max pass still owns correctness.

**Search first, and it paid off.** [py2max](https://github.com/shakfu/py2max) already
reads `.maxpat`/`.maxhelp` and generates SVG previews without Max — MIT, no runtime
dependencies, fully typed, ~198 commits with CI. So this is very likely a wrapper,
not a renderer. The task below is written to find that out before building anything.
([Max2Vector](https://github.com/jacobunknown/Max2Vector) also exists but is a web
app its author calls "sloppily put together" — worth a look only if py2max fails.)

Related: `~/Documents/Obsidian/Notes/Projects/2026/Noise Wrangler Max Library.md`.

---

You are Fable, running an autonomous build. Work set-and-forget: evaluate, then build
only the gap, then verify and report. Delegate mechanical work to cheaper models and
keep judgment at the helm.

**Do not start by writing a renderer.** Almost all of this probably already exists.

## The goal

Given a `.maxpat` or `.maxhelp` file, produce a **PNG** that a vision-capable model
can read well enough to understand what the patch does.

PNG is a hard requirement, not a preference — Claude's file reader presents PNG and
JPG visually but does not render SVG. SVG as an intermediate is fine.

Use `python` (not `python3`) on this machine.

## What the reader actually needs

The reader is a model, not a person, and that changes the requirements. Judge py2max
against *these*, not against how much it looks like Max.

**The image and the JSON are complementary, not substitutes.** The JSON is already
unambiguous about connectivity; in a dense patch, lines crossing near boxes are
ambiguous in any picture. What the JSON destroys — and only an image restores — is:

1. **Spatial grouping.** Which objects belong together. A patch's layout is its
   documentation and it is currently invisible.
2. **Flow direction and right-to-left ordering.** Max executes outlets right to left;
   position encodes that. From JSON it has to be computed every time.
3. **Gestalt** — how many distinct regions a patch has, where the signal path runs.

So the bar is lower than "faithful renderer" but sharper in one place:

4. **Legible object text is non-negotiable.** If `expr ((($i1 + 64) & 127) - 64) / 127.`
   can't be read at the image's resolution, the render has failed regardless of how
   correct it is. Scale beats fidelity. Test at the resolution the Read tool actually
   presents.

5. **Box IDs drawn on or beside each box** — small, greyed, optional flag. No human
   wants this, so no general-purpose renderer will have it, and it is the single
   highest-value addition here: seeing `obj-23` in the image and being able to grep
   `obj-23` in the JSON links the two representations. Orient in the picture, verify
   the exact wiring in the file. **If py2max lacks this, add it — it is worth more
   than any fidelity improvement.**

6. **Signal vs message connections** distinguished, so audio-rate paths read at a
   glance.

## Phase 1 — evaluate what exists (do this first)

Install [py2max](https://github.com/shakfu/py2max) and drive it against real files.
It claims to load existing patches (`Patcher.from_file()`) and to "generate
high-quality SVG previews without Max", with a `show_ports=True` option — which
covers the part that would otherwise be hardest to get right, the inlet and outlet
anchor geometry.

Convert its SVG to PNG and run **the acceptance test** below.

**Kill criterion: if py2max's output passes the acceptance test, stop building.**
Write a thin wrapper — CLI, batch mode over a directory, SVG→PNG conversion, sane
resolution — and ship that. Report what you did *not* need to build.

## Phase 2 — build only the gap

Only if Phase 1 falls short, and only for what specifically fell short. Likely
candidates, in the order they matter:

1. **Legibility at Claude's reading resolution** — text too small, boxes too tight.
   Often fixable by scaling, not by rewriting.
2. **Signal vs message connections.** Anything whose source `outlettype` is
   `"signal"` carries audio; Max draws those thicker. This aids reading a lot and
   py2max may not distinguish them.
3. **Message boxes vs object boxes vs comments** rendered distinguishably.
4. **Subpatchers** — nested `patcher` objects rendered as separate images named after
   parent plus subpatcher. Do not inline them.
5. **Dense patches** — whether a 189-box patch stays readable or needs tiling.

Prefer contributing a patch upstream or subclassing over forking wholesale.

## The data model, if you need to extend

Root has `patcher` containing `boxes` and `lines`. Each `boxes[].box` carries `id`,
`maxclass` (`newobj`, `message`, `comment`, `inlet`, `outlet`, `button`, `toggle`,
`panel`, `bpatcher`, `live.dial`, `flonum`, `matrixctrl`, …), `text`, `numinlets`,
`numoutlets`, `patching_rect` as `[x, y, w, h]` absolute, `outlettype` per outlet
(`""` message, `"signal"` audio), optional `presentation_rect`, optional nested
`patcher`, and `name` on bpatchers. Each `lines[].patchline` has
`source: [box_id, outlet_index]` and `destination: [box_id, inlet_index]`. Every box
already carries absolute coordinates — there is no layout to compute.

## Test material on this machine

In increasing complexity:

1. `~/Documents/Max 9/Packages/Noise Wrangler Library/patchers/nwl.baap~.maxpat` —
   trivial. Check anchors land correctly.
2. `.../patchers/nwl.fishymetro.maxpat` — instantiates child abstractions.
3. `.../help/nwl.fishymetro.maxhelp` — ~36 objects, UI objects, comments.
   **This is the acceptance test.**
4. `.../patchers/` — all 18, batch mode, nothing crashes.
5. `~/Music/Projects/230125-Chaos-Conductor/MIDItoSamplerDials.maxpat` — 7280 lines,
   189 boxes. Stress test: completes, and still readable at that density?

## Acceptance criterion

Render `nwl.fishymetro.maxhelp`, then open the PNG with the Read tool and describe
what the patch does **without consulting the JSON**. If that description is accurate
and reasonably complete, the tool works. If not, name specifically what was
illegible and fix that — do not declare success because a file was produced.

State the limit plainly in your report: a correct render says nothing about whether
a patch behaves correctly.

## Ground truth

JP will supply one screen capture of a real patch in Max for comparison. If it is not
in this directory when you start, build against the criterion above and flag in your
report that fidelity is unvalidated. Do not block on it.

## Out of scope

Editing or writing patches. Round-tripping. Pixel-perfect Max fidelity. A GUI.
Presentation mode (note whether a box has a `presentation_rect`; don't render it).
Packaging. `.gendsp` internals.

## Delegation

- **Phase 1 evaluation** — install, run, convert, look. Needs vision for the
  judgement, so the acceptance test runs at the helm. The mechanical driving can go
  to Sonnet.
- **Wrapper / CLI / batch mode** — well-specified, delegate to Sonnet or Haiku.
- **Any rendering geometry you end up writing** — keep close. A bad anchor rule
  quietly ruins every render and is hard to spot from the code.
- **Batch testing across the 18 patchers** — parallel, cheap model, one report.

Tests where they earn their place: anchor geometry and patchline resolution if you
write them. Not the drawing code.

## Report at the end

What already existed and what you therefore did not build; what you did build and
why; the acceptance test result quoted in full; what is unvalidated; what next.
