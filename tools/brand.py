"""Draws the Er. Rajeev logo files as outlines, so they never depend on an installed font.
The full stop of "Er." and the dot of the j are two places, and the line between them is the work travelling.
Run: python tools/brand.py unbounded-latin-wght-normal.woff2 static/img  (font: npm package @fontsource-variable/unbounded)"""
import io, pathlib, sys
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": 700}); font.flavor = None
out = pathlib.Path(sys.argv[2])
glyphs, cmap, upm = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm
INK, NIGHT, SUN, LIVE = "#12142e", "#1a1c4e", "#ff6f3c", "#45c9a5"

def contours(ch):
    pen = DecomposingRecordingPen(glyphs); glyphs[cmap[ord(ch)]].draw(pen); part = []
    for op in pen.value:
        part.append(op)
        if op[0] in ("closePath", "endPath"): yield part; part = []

def word(text, x, y, size, gap=0):
    """Outlines without the full stop and the j's dot, and where those two dots sit."""
    s, d, dots = size / upm, "", []
    for ch in text:
        for part in contours(ch) if ch != " " else ():
            b = BoundsPen(glyphs); [getattr(b, op)(*a) for op, a in part]; x0, y0, x1, y1 = b.bounds
            if ch == "." or (ch == "j" and y0 > upm * .5): dots.append((x + (x0 + x1) / 2 * s, y - (y0 + y1) / 2 * s, (y1 - y0) / 2 * s)); continue
            p = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip(".")); t = TransformPen(p, (s, 0, 0, -s, x, y)); [getattr(t, op)(*a) for op, a in part]; d += p.getCommands()
        x += glyphs[cmap[ord(ch)]].width * s * (.62 if ch == " " else 1) + gap
    return d, dots, x

def logo(colour, name):
    d, (a, b), w = word("Er. Rajeev", 1, 47, 40, -.4); r = 5
    arc = f"M{a[0]:.1f} {a[1]-r-2.5:.1f}C{a[0]+1:.1f} {b[1]-13:.1f} {b[0]-16:.1f} {b[1]-19:.1f} {b[0]-3.5:.1f} {b[1]-r-1.2:.1f}"
    (out / name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {round(w+1)} 60" role="img" aria-label="Er. Rajeev"><path d="{d}" fill="{colour}"/><path d="{arc}" fill="none" stroke="{SUN}" stroke-width="2.6" stroke-linecap="round"/><circle cx="{a[0]:.1f}" cy="{47-r}" r="{r}" fill="{SUN}"/><circle cx="{b[0]:.1f}" cy="{b[1]:.1f}" r="{r}" fill="{SUN}"/></svg>')

logo(INK, "logo.svg"); logo("#fff", "logo-light.svg")
d, _, w = word("Er", 0, 0, 34); d, _, _ = word("Er", 6, 50, 34)
(out / "icon.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="15" fill="{NIGHT}"/><path d="{d}" fill="#fff"/><path d="M53.500 38C54 22 46 12 26 14.500" fill="none" stroke="{SUN}" stroke-width="4" stroke-linecap="round"/><circle cx="53.500" cy="45" r="5.500" fill="{SUN}"/><circle cx="19" cy="15" r="5" fill="{LIVE}"/></svg>')
