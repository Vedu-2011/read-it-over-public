# Pulls the outlines of "4" and "?" from Lexend (SemiBold instance) as SVG path data for the 3D fraction.
# usage: python3 web/scripts/glyph-paths.py <Lexend.ttf> > web/components/three/glyphs.json
import json, sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

font = TTFont(sys.argv[1])
if "fvar" in font:
    from fontTools.varLib.instancer import instantiateVariableFont
    font = instantiateVariableFont(font, {"wght": 600})
gs = font.getGlyphSet()
cmap = font.getBestCmap()
out = {"unitsPerEm": font["head"].unitsPerEm, "glyphs": {}}
for ch in "4?":
    name = cmap[ord(ch)]
    pen = SVGPathPen(gs)
    gs[name].draw(pen)
    b = BoundsPen(gs); gs[name].draw(b)
    out["glyphs"][ch] = {"d": pen.getCommands(), "advance": gs[name].width, "bounds": b.bounds}
print(json.dumps(out))
