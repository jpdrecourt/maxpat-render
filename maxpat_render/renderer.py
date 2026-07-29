"""Render .maxpat/.maxhelp files to PNG images a vision model can read.

Built on py2max (parsing, box shapes, port geometry, patchlines). This module
adds only what py2max's SVG export lacks for machine reading:

- box IDs drawn small and grey above each box, so the image and the JSON can
  be cross-referenced (see ``obj-23`` in the picture, grep ``obj-23`` in the file)
- comment and message text wrapped inside the box rect instead of running off
  the canvas (Max wraps; a single SVG <text> does not)
- no port dots on comments (Max draws none; py2max draws one)
- subpatchers rendered recursively as separate images, never inlined
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from py2max import Patcher
from py2max.export import svg as up  # upstream helpers: shapes, ports, lines

# Machine-first palette, overriding upstream's Max-approximation. The reader
# is a vision model working alongside the JSON, so the image's channels are
# tuned for what the JSON hides: box category at a glance (hue, which
# survives downsampling; near-identical greys don't) and spatial grouping
# (dark strokes on a white canvas keep box edges alive when scaled down).
# Upstream reads these module globals at call time, so patching them here
# restyles its shape/port helpers without touching their geometry.
up.BG_COLOR = "#ffffff"  # white canvas: highest text/edge contrast
up.BOX_FILL = "#f0f0f0"  # object boxes: neutral, defined by their stroke
up.BOX_STROKE = "#4a4a4a"  # dark edges are the grouping signal
up.MESSAGE_FILL = "#bcd9f5"  # messages = blue: data, not computation
up.COMMENT_FILL = "#fdf3a8"  # comments = yellow: prose
up.SUBPATCHER_FILL = "#bfe6bf"  # embedded patchers = green: go look inside
up.UI_FILL = "#f7f2ea"  # UI widgets: warm off-white, glyph carries meaning
up.LINE_COLOR = "#3c3c3c"  # message cables darker for the white canvas
WIRELESS_FILL = "#f2cfe8"  # send/receive/pv = pink: invisible connectivity
TITLE_COLOR = up.TEXT_COLOR

# Objects that connect wirelessly — the one kind of connectivity no cable
# shows. Spotting these instantly matters more than any styling.
_WIRELESS = {"s", "send", "r", "receive", "send~", "receive~",
             "pv", "value", "v", "forward"}

# Audio-rate outlet types. Plain matching against "signal" alone demotes an
# mc.* patch's main audio path to a thin message cable — the worst possible
# inversion for a reader.
_SIGNAL_TYPES = ("signal", "multichannelsignal")


def _mc_port_color(types, idx):
    if idx < len(types) and types[idx] in _SIGNAL_TYPES:
        return up.SIGNAL_PORT_COLOR
    return up.MESSAGE_PORT_COLOR


up._port_color = _mc_port_color  # upstream checks == "signal" only

ID_COLOR = "#7a2d8f"  # violet: absent from the box/cable palette, pops at small size
ID_FONT_SIZE = 7.0
LINE_HEIGHT = 1.18  # Max's Arial line spacing; 1.25 made correct wraps overflow
TITLE_SIZE = 14.0
MIN_FONT = 8.0  # floor for the shrink-to-fit fallback on overflowing comments

# Per-glyph advance widths as fractions of font size, from Arial metrics.
# Uniform averages over-wrap narrow words ("reset" -> "rese/t"); tracking real
# advances keeps our wrap points aligned with the box heights Max computed,
# so wrapped comments stay inside the rects the file gives them.
_GLYPH_W = {}
for _chars, _w in [
    ("ijl.,:;'|!", 0.23),
    ("It()[]{}-\"`", 0.33),
    ("tf ", 0.28),
    ("r", 0.34),
    ("sckvxyz*", 0.50),
    ("FLTZ", 0.61),
    ("mM", 0.83),
    ("w%", 0.72),
    ("W@", 0.95),
]:
    for _c in _chars:
        _GLYPH_W[_c] = _w
_W_UPPER = 0.70
_W_DEFAULT = 0.556  # most lowercase, digits, $ # ~ + = & ?


def _text_w(s: str, font_size: float) -> float:
    """Approximate rendered width of ``s`` in pixels."""
    total = 0.0
    for ch in s:
        w = _GLYPH_W.get(ch)
        if w is None:
            w = _W_UPPER if ch.isupper() else _W_DEFAULT
        total += w
    return total * font_size


# --------------------------------------------------------------------------- #
# Text wrapping
# --------------------------------------------------------------------------- #
def _wrap(text: str, box_w: float, font_size: float) -> List[str]:
    """Greedy word-wrap to fit ``box_w`` pixels at ``font_size``."""
    avail = max(20.0, box_w - 7)
    lines: List[str] = []
    for para in str(text).splitlines() or [""]:
        words = para.split(" ")
        cur = ""
        for w in words:
            cand = f"{cur} {w}" if cur else w
            if _text_w(cand, font_size) <= avail:
                cur = cand
                continue
            if cur:
                lines.append(cur)
            # hard-break words longer than a line
            while _text_w(w, font_size) > avail:
                cut = max(1, int(len(w) * avail / _text_w(w, font_size)))
                lines.append(w[:cut])
                w = w[cut:]
            cur = w
        lines.append(cur)
    return lines


def _font_size(box: object) -> float:
    kw = getattr(box, "_kwds", None)
    if isinstance(kw, dict):
        try:
            fs = float(kw.get("fontsize", 0))
            if fs > 0:
                return fs
        except (TypeError, ValueError):
            pass
    return float(up.TEXT_FONT_SIZE)


def _fit_font(text: str, w: float, h: float, font_size: float) -> float:
    """Shrink ``font_size`` (never below MIN_FONT) until the wrapped text fits
    inside ``h``. Max autosizes comment heights to their text, so when our
    estimate needs more lines than the rect holds, the estimate is what's
    wrong — slightly smaller text beats garbled overlap with the box below."""
    fs = font_size
    while fs > MIN_FONT:
        if len(_wrap(text, w, fs)) * fs * LINE_HEIGHT + 4 <= h + 3:
            return fs
        fs -= 0.5
    return fs


def _wrapped_text_svg(
    x: float, y: float, w: float, text: str, color: str, font_size: float,
    fit_h: Optional[float] = None,
) -> Tuple[str, float]:
    """Multi-line <text>. Returns (svg, total height used)."""
    if fit_h is not None:
        font_size = _fit_font(text, w, fit_h, font_size)
    lines = _wrap(text, w, font_size)
    lh = font_size * LINE_HEIGHT
    tspans = []
    for i, line in enumerate(lines):
        ty = y + font_size + i * lh
        tspans.append(
            f'<text x="{x + 4}" y="{ty:.1f}" '
            f'font-family="{up.TEXT_FONT_FAMILY}" font-size="{font_size}" '
            f'fill="{color}">{up._escape_text(line)}</text>'
        )
    return "\n".join(tspans), len(lines) * lh + 4


# --------------------------------------------------------------------------- #
# Patchlines (delegates geometry to upstream; honors color/midpoints/hidden)
# --------------------------------------------------------------------------- #
def _render_patchline(line: object, patcher: Patcher) -> str:
    src_id = getattr(line, "src", None)
    dst_id = getattr(line, "dst", None)
    if not src_id or not dst_id:
        return ""
    src_box = patcher._objects.get(src_id)
    dst_box = patcher._objects.get(dst_id)
    if not src_box or not dst_box:
        return ""

    source = getattr(line, "source", [src_id, 0])
    destination = getattr(line, "destination", [dst_id, 0])
    src_port = int(source[1]) if len(source) > 1 else 0
    dst_port = int(destination[1]) if len(destination) > 1 else 0

    x1, y1 = up._get_port_position(src_box, src_port, is_outlet=True)
    x2, y2 = up._get_port_position(dst_box, dst_port, is_outlet=False)

    out_types = up._outlet_types(src_box)
    is_signal = src_port < len(out_types) and out_types[src_port] in _SIGNAL_TYPES
    # Cables are colored by function (signal vs message) only. Author-set cord
    # colors are styling against the author's own Max theme — not portable
    # semantics; the reader derives a path's meaning from analysis, not from
    # trusting decoration.
    color = up.SIGNAL_LINE_COLOR if is_signal else up.LINE_COLOR
    width = up.SIGNAL_LINE_WIDTH if is_signal else up.LINE_WIDTH

    # Max hides these cords entirely; draw them dashed and faint instead so
    # the connection is visible without pretending the author showed it.
    dash = ' stroke-dasharray="4 3" opacity="0.45"' if _is_hidden(line) else ""

    pts = [(x1, y1)]
    mids = getattr(line, "midpoints", None)
    if isinstance(mids, (list, tuple)) and len(mids) >= 2:
        it = iter(mids)
        pts.extend((float(mx), float(my)) for mx, my in zip(it, it))
    pts.append((x2, y2))
    points = " ".join(f"{px},{py}" for px, py in pts)
    return (
        f'<polyline points="{points}" fill="none" stroke="{color}" '
        f'stroke-width="{width}" stroke-linecap="round" '
        f'stroke-linejoin="round"{dash} />'
        + _arrowhead(pts, color)
    )


def _arrowhead(pts: List[Tuple[float, float]], color: str) -> str:
    """Small triangle at the destination end of a cable.

    Max draws no arrows — humans know outlets are on the bottom. A vision
    model reading a static image gets no such prior: a cable running upward
    (feedback) is otherwise indistinguishable from one running down, and
    feedback is exactly the structure worth noticing.
    """
    import math

    (px, py), (dx, dy) = pts[-2], pts[-1]
    ang = math.atan2(dy - py, dx - px)
    size = 5.0
    spread = 0.48  # radians off the shaft, per side
    p1 = (dx - size * math.cos(ang - spread), dy - size * math.sin(ang - spread))
    p2 = (dx - size * math.cos(ang + spread), dy - size * math.sin(ang + spread))
    return (
        f'<polygon points="{dx},{dy} {p1[0]:.1f},{p1[1]:.1f} '
        f'{p2[0]:.1f},{p2[1]:.1f}" fill="{color}" />'
    )


def _is_hidden(obj: object) -> bool:
    try:
        return bool(int(getattr(obj, "hidden", 0) or 0))
    except (TypeError, ValueError):
        return False


# --------------------------------------------------------------------------- #
# Box rendering (delegates to upstream, overrides comments/messages/IDs)
# --------------------------------------------------------------------------- #
def _is_wireless(box: object) -> bool:
    """True for objects that connect wirelessly (send/receive/pv families)."""
    if getattr(box, "maxclass", "") != "newobj":
        return False
    text = str(getattr(box, "text", "") or "")
    first = text.split(" ", 1)[0] if text else ""
    return first in _WIRELESS


def _number_value(box: object) -> Optional[str]:
    """The saved initial value of a number/flonum box, formatted as Max shows
    it, or None when the file carries no value."""
    saved = getattr(box, "saved_attribute_attributes", None)
    initial = None
    if isinstance(saved, dict):
        valueof = saved.get("valueof")
        if isinstance(valueof, dict) and valueof.get("parameter_initial_enable"):
            pi = valueof.get("parameter_initial")
            if isinstance(pi, (list, tuple)) and pi:
                initial = pi[0]
            elif isinstance(pi, (int, float)):
                initial = pi
    is_float = getattr(box, "maxclass", "") == "flonum"
    if initial is None:
        return "0." if is_float else "0"  # what an unset box displays in Max
    if is_float:
        f = float(initial)
        return f"{f:g}." if f == int(f) else f"{f:g}"
    return f"{int(initial)}"
def _needs_wrap(text: str, w: float, font_size: float) -> bool:
    # 10% grace: a message box was sized by its author to fit its text, so a
    # marginal estimate should stay single-line rather than mis-wrap.
    return _text_w(str(text), font_size) > (w - 7) * 1.10


def _comment_overflow(box: object) -> float:
    """Extra height (px) a wrapped comment needs below its rect, or 0."""
    r = up._rect_of(box)
    text = getattr(box, "text", "") or ""
    if r is None or not text:
        return 0.0
    _, _, w, h = r
    fs = _fit_font(text, w, h, _font_size(box))
    used = len(_wrap(text, w, fs)) * fs * LINE_HEIGHT + 4
    return max(0.0, used - h)


def _render_box(box: object, show_ids: bool) -> str:
    r = up._rect_of(box)
    if r is None:
        return ""
    x, y, w, h = r
    maxclass = getattr(box, "maxclass", "newobj")
    parts: List[str] = []

    value = _number_value(box) if maxclass in ("number", "flonum") else None
    if _is_wireless(box):
        parts.append(up._rect(x, y, w, h, WIRELESS_FILL, up.BOX_STROKE))
        parts.append(
            up._text_svg(x, y, h, getattr(box, "text", ""), up.TEXT_COLOR)
        )
        ports = up._render_ports(box, x, y, w, h)
        if ports:
            parts.append(ports)
    elif value is not None:
        fill, stroke, text_color = up._box_colors(box)
        parts.append(up._rect(x, y, w, h, fill, stroke))
        parts.append(up._number_glyph(x, y, w, h, stroke))
        parts.append(up._text_svg(x, y, h, value, text_color, x_offset=10.0))
        ports = up._render_ports(box, x, y, w, h)
        if ports:
            parts.append(ports)
    elif maxclass == "comment":
        fill, stroke, text_color = up._box_colors(box)
        parts.append(up._rect(x, y, w, h, fill, stroke))
        text = getattr(box, "text", "") or ""
        if text:
            svg, _ = _wrapped_text_svg(
                x, y, w, text, text_color, _font_size(box), fit_h=h
            )
            parts.append(svg)
        # no ports: Max draws none on comments
    elif maxclass == "message" and _needs_wrap(
        getattr(box, "text", "") or "", w, _font_size(box)
    ):
        fill, stroke, text_color = up._box_colors(box)
        parts.append(up._message_shape(x, y, w, h, fill, stroke))
        svg, _ = _wrapped_text_svg(
            x, y, w, getattr(box, "text", ""), text_color, _font_size(box)
        )
        parts.append(svg)
        ports = up._render_ports(box, x, y, w, h)
        if ports:
            parts.append(ports)
    else:
        parts.append(up._render_box(box, show_ports=True))

    if _is_hidden(box):
        # Max doesn't draw hidden boxes at all; keep them visible but faint.
        parts = [f'<g opacity="0.4">{"".join(parts)}</g>']

    if show_ids:
        box_id = getattr(box, "id", None)
        if box_id:
            # halo in the canvas color keeps the label legible when it lands
            # on a neighboring box's border or another id
            parts.append(
                f'<text x="{x}" y="{y - 2}" font-family="{up.TEXT_FONT_FAMILY}" '
                f'font-size="{ID_FONT_SIZE}" fill="{ID_COLOR}" '
                f'stroke="{up.BG_COLOR}" stroke-width="2" paint-order="stroke">'
                f"{up._escape_text(box_id)}</text>"
            )
    return "\n".join(p for p in parts if p)


# --------------------------------------------------------------------------- #
# Document
# --------------------------------------------------------------------------- #
def patch_viewbox(patcher: Patcher) -> Tuple[float, float, float, float]:
    """Upstream viewbox, grown so wrapped comments that run below their rect
    stay on the canvas."""
    vx, vy, vw, vh = up._calculate_viewbox(patcher)
    for box in patcher._boxes:
        if getattr(box, "maxclass", "") == "comment":
            r = up._rect_of(box)
            if r:
                bottom = r[1] + r[3] + _comment_overflow(box) + up.PADDING
                vh = max(vh, bottom - vy)
    return vx, vy, vw, vh



def build_svg(
    patcher: Patcher,
    title: Optional[str] = None,
    show_ids: bool = True,
    viewbox: Optional[Tuple[float, float, float, float]] = None,
) -> str:
    if viewbox is not None:
        vx, vy, vw, vh = viewbox
    else:
        vx, vy, vw, vh = patch_viewbox(patcher)

    title_h = TITLE_SIZE * 2 if title else 0.0
    parts: List[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{vx} {vy - title_h} {vw} {vh + title_h}" '
        f'width="{vw}" height="{vh + title_h}">',
        f'<rect x="{vx}" y="{vy - title_h}" width="{vw}" height="{vh + title_h}" '
        f'fill="{up.BG_COLOR}" />',
    ]
    if title:
        parts.append(
            f'<text x="{vx + 8}" y="{vy - title_h + TITLE_SIZE + 2}" '
            f'font-family="{up.TEXT_FONT_FAMILY}" font-size="{TITLE_SIZE}" '
            f'font-weight="bold" fill="{up.TEXT_COLOR}">{up._escape_text(title)}</text>'
        )

    if not patcher._boxes:
        # An empty subpatcher is legitimate (help-file "?" tabs are populated
        # at runtime); say so, or the blank canvas reads as a render failure.
        parts.append(
            f'<text x="{vx + vw / 2}" y="{vy + vh / 2}" text-anchor="middle" '
            f'font-family="{up.TEXT_FONT_FAMILY}" font-size="{TITLE_SIZE}" '
            f'fill="#909090">(empty patcher — 0 boxes in file)</text>'
        )

    parts.append("<!-- patchlines -->")
    for line in patcher._lines:
        s = _render_patchline(line, patcher)
        if s:
            parts.append(s)

    parts.append("<!-- boxes -->")
    for box in patcher._boxes:
        s = _render_box(box, show_ids)
        if s:
            parts.append(s)

    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# Subpatcher discovery
# --------------------------------------------------------------------------- #
def _sanitize(name: str) -> str:
    return re.sub(r"[^\w.~-]+", "_", name.strip()) or "sub"


def iter_patchers(
    patcher: Patcher, prefix: str
) -> Iterator[Tuple[str, str, Patcher]]:
    """Yield (name_chain, title_suffix, patcher) for this patcher and all
    nested subpatchers, depth-first. Never inlines."""
    yield prefix, "", patcher
    for box in patcher._boxes:
        sub = getattr(box, "subpatcher", None)
        if sub is None:
            continue
        text = str(getattr(box, "text", "") or "")
        label = text[2:] if text.startswith("p ") else (text or "patcher")
        name = f"{prefix}.{_sanitize(label)}"
        box_id = getattr(box, "id", "?")
        for chain, suffix, p in iter_patchers(sub, name):
            extra = f" [{text}] ({box_id})" if p is sub else suffix
            yield chain, extra, p


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
TILE_OVERLAP = 60.0  # patch-units shared between adjacent tiles, so no box
# is only ever seen cut in half at a tile seam


def render_file(
    path: Path,
    out_dir: Path,
    zoom: float = 2.0,
    show_ids: bool = True,
    recurse: bool = True,
    svg_too: bool = False,
    tile_px: int = 4000,
) -> List[Path]:
    """Render one .maxpat/.maxhelp to PNG(s) in out_dir. Returns paths written.

    A patch whose canvas exceeds ``tile_px`` rendered pixels in either axis is
    written as the full (downsample-only) overview PLUS a grid of overlapping
    tiles at full zoom, named ``<name>.tile-r<row>c<col>.png``. ``tile_px=0``
    disables tiling.
    """
    import resvg_py

    patcher = Patcher.from_file(str(path))
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    def _write(svg: str, stem: str, z: float) -> None:
        png_path = out_dir / f"{stem}.png"
        png_path.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, zoom=z)))
        written.append(png_path)
        if svg_too:
            svg_path = out_dir / f"{stem}.svg"
            svg_path.write_text(svg, encoding="utf-8")
            written.append(svg_path)

    targets = list(iter_patchers(patcher, path.name)) if recurse else [
        (path.name, "", patcher)
    ]
    for chain, suffix, p in targets:
        title = chain + suffix
        _write(build_svg(p, title=title, show_ids=show_ids), chain, zoom)

        vx, vy, vw, vh = patch_viewbox(p)
        if not tile_px or (vw * zoom <= tile_px and vh * zoom <= tile_px):
            continue
        import math

        cols = max(1, math.ceil(vw * zoom / tile_px))
        rows = max(1, math.ceil(vh * zoom / tile_px))
        tw, th = vw / cols, vh / rows
        for row in range(rows):
            for col in range(cols):
                tx = vx + col * tw - (TILE_OVERLAP if col else 0)
                ty = vy + row * th - (TILE_OVERLAP if row else 0)
                tvw = tw + (TILE_OVERLAP if col else 0) + (
                    TILE_OVERLAP if col < cols - 1 else 0
                )
                tvh = th + (TILE_OVERLAP if row else 0) + (
                    TILE_OVERLAP if row < rows - 1 else 0
                )
                svg = build_svg(
                    p,
                    title=f"{title} — tile r{row}c{col} of {rows}x{cols}",
                    show_ids=show_ids,
                    viewbox=(tx, ty, tvw, tvh),
                )
                _write(svg, f"{chain}.tile-r{row}c{col}", zoom)
    return written
