"""Draws the Er. Rajeev logo files as outlines, so they never depend on an installed font.
A small "Er" mark, with the name beside it where there is room.
Run: python tools/brand.py static/fonts/mona-sans.woff2 static/img  (needs fonttools and brotli)"""
import pathlib, sys
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

out = pathlib.Path(sys.argv[2]); INK, TEAL, MINT = "#12262b", "#0b5a64", "#7fc4c4"

def word(text, x, y, size, wght, wdth, gap=0):
    font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": wght, "wdth": wdth}); glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    s = size / font["head"].unitsPerEm; d = ""
    for ch in text:
        p = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip(".")); glyphs[cmap[ord(ch)]].draw(TransformPen(p, (s, 0, 0, -s, x, y))); d += p.getCommands(); x += glyphs[cmap[ord(ch)]].width * s + gap
    return d, x - gap

_, end = word("Er", 0, 0, 27, 700, 112, -.4)
def mark(ground, ink, dot):
    x = (48 - end - 6.4) / 2; d, e = word("Er", x, 33.6, 27, 700, 112, -.4)
    return f'<rect width="48" height="48" rx="9" fill="{ground}"/><path d="{d}" fill="{ink}"/><circle cx="{e+3.6:.2f}" cy="31.2" r="2.5" fill="{dot}"/>'
name, w = word("Rajeev", 61, 33.4, 29, 640, 106, -.5)
for file, ground, ink, dot, text in (("logo.svg", INK, "#fff", MINT, INK), ("logo-light.svg", "#fff", INK, TEAL, "#fff")):
    (out / file).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {round(w + 1)} 48" role="img" aria-label="Er. Rajeev">{mark(ground, ink, dot)}<path d="{name}" fill="{text}"/></svg>')
(out / "icon.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">{mark(INK, "#fff", MINT)}</svg>')
