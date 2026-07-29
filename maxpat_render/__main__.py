"""CLI: render .maxpat/.maxhelp files to PNG.

    python -m maxpat_render FILE_OR_DIR [...] [-o OUTDIR] [--zoom N]
                            [--no-ids] [--no-subpatchers] [--svg]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .renderer import render_file

EXTENSIONS = (".maxpat", ".maxhelp", ".rbnopat", ".amxd")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="maxpat_render",
        description="Render Max/MSP patch files to PNG images readable by a vision model.",
    )
    ap.add_argument("inputs", nargs="+", help="patch files and/or directories")
    ap.add_argument("-o", "--out", default="out", help="output directory (default: ./out)")
    ap.add_argument("--zoom", type=float, default=2.0, help="raster scale (default: 2.0)")
    ap.add_argument("--no-ids", action="store_true", help="omit obj-N id labels")
    ap.add_argument(
        "--no-subpatchers", action="store_true", help="do not render nested patchers"
    )
    ap.add_argument("--svg", action="store_true", help="also keep intermediate SVG")
    ap.add_argument(
        "--tile-px",
        type=int,
        default=4000,
        help="tile patches larger than this many rendered pixels (0 = never tile; default 4000)",
    )
    args = ap.parse_args(argv)

    files: list[Path] = []
    for inp in args.inputs:
        p = Path(inp)
        if p.is_dir():
            files.extend(
                f for f in sorted(p.iterdir()) if f.suffix.lower() in EXTENSIONS
            )
        elif p.is_file():
            files.append(p)
        else:
            print(f"warning: {p} not found, skipping", file=sys.stderr)

    if not files:
        print("no input files", file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    failures = 0
    for f in files:
        try:
            written = render_file(
                f,
                out_dir,
                zoom=args.zoom,
                show_ids=not args.no_ids,
                recurse=not args.no_subpatchers,
                svg_too=args.svg,
                tile_px=args.tile_px,
            )
            for w in written:
                print(w)
        except Exception as e:  # keep batch going; report at the end
            failures += 1
            print(f"ERROR rendering {f}: {type(e).__name__}: {e}", file=sys.stderr)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
