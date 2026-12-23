# Cuts Question 16 out of the real released page (NY 2023 Grade 3, Session 1, PDF page 9) for the home page scene.
# Writes public/q16/page.png (the crop as printed), public/q16/blank.png (same crop with the moving marks painted white),
# one PNG per mark in public/q16/, and lib/q16-marks.json (each mark's box in crop pixels and its order in the file).
# usage (from the ForgeHacks home folder, so `engine` imports): .venv/bin/python <site>/web/scripts/q16-sprites.py <site>/web
# The site loads WebP copies of page.png and bars.png: afterwards run `cwebp public/q16/page.png -o public/q16/page.webp` (and bars).
import json, sys
from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image, ImageDraw
from engine.glyphs import read_pages

web = Path(sys.argv[1])
pdf_path = web / "public/samples/ny2023-grade3-page9.pdf"
SCALE = 6  # px per PDF point
X0, X1, Y0, Y1 = 64.0, 290.0, 312.0, 503.0  # crop box in PDF points (y up)

pdf_bytes = pdf_path.read_bytes()
page = pdfium.PdfDocument(pdf_bytes)[0]
H = page.get_height()
full = page.render(scale=SCALE).to_pil().convert("RGB")
crop = full.crop((round(X0 * SCALE), round((H - Y1) * SCALE), round(X1 * SCALE), round((H - Y0) * SCALE)))
W_, H_ = crop.size

def to_px(b):
    x0, y0, x1, y1 = b
    return [ (x0 - X0) * SCALE, (Y1 - y1) * SCALE, (x1 - X0) * SCALE, (Y1 - y0) * SCALE ]

pc = read_pages(pdf_bytes)[0]
gl = pc.glyphs
text = "".join(g.ch or "" for g in gl)
start = text.find("Which")
stem = [g for g in gl[start:start + 31]]  # "Which fraction is equivalent to"
assert "".join(g.ch for g in stem) == "Which fraction is equivalent to", "".join(g.ch for g in stem)
by_i = {g.i: g for g in gl}
marks = []
def union(bs):
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
marks.append({"id": "stem", "text": "Which fraction is equivalent to", "pdf": union([g.bbox for g in stem])})
q = next(g for g in gl[start:start + 40] if g.ch == "?")
seq = [("q", "?", q)]
after = [by_i[i] for i in range(q.i + 1, q.i + 15)]
names = ["n4top", "n4bot", "A", "A2", "A1", "B", "B2", "B2b", "C", "C4", "C1", "D", "D4", "D2"]
for n, g in zip(names, after):
    seq.append((n, g.ch, g))
for n, ch, g in seq:
    marks.append({"id": n, "text": ch, "pdf": g.bbox})
# file order = the order the marks are stored in the content stream (what a reader without tags gets)
for k, m in enumerate(marks):
    m["order"] = k
    x0, y0, x1, y1 = to_px(m["pdf"])
    pad = 0.6 * SCALE
    m["box"] = [round(x0 - pad), round(y0 - pad), round(x1 + pad), round(y1 + pad)]
# fraction bars: dark rows between each top and bottom digit (drawn as lines, not text; they stay on the page)
out = web / "public/q16"
out.mkdir(parents=True, exist_ok=True)
crop.save(out / "page.png", optimize=True)
blank = crop.copy()
d = ImageDraw.Draw(blank)
for m in marks:
    sprite = crop.crop(tuple(m["box"]))
    # white -> transparent so a sprite can fly over a dark scene
    rgba = sprite.convert("RGBA")
    px = rgba.load()
    for yy in range(rgba.height):
        for xx in range(rgba.width):
            r, g_, b, _ = px[xx, yy]
            lum = (r + g_ + b) / 3
            a = max(0, min(255, round((255 - lum) * 255 / 200)))
            px[xx, yy] = (0, 0, 0, a)
    rgba.save(out / f"{m['id']}.png", optimize=True)
    d.rectangle(m["box"], fill=(255, 255, 255))
blank.save(out / "blank.png", optimize=True)
meta = {"source": "NY State 2023 Grade 3 Mathematics Test, Session 1, PDF page 9, question 16", "scale": SCALE,
        "cropPdf": [X0, Y0, X1, Y1], "size": [W_, H_],
        "marks": [{k: m[k] for k in ("id", "text", "order", "box")} for m in marks]}
(web / "lib/q16-marks.json").write_text(json.dumps(meta, indent=1) + "\n")
print(W_, H_, len(marks))
