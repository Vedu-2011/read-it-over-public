# Traces the real printed marks on released, non-frozen test pages into SVG paths, so the site can draw them huge and sharp.
# Nothing is redrawn or swapped for a font: each path is the outline of the ink PDFium renders from the PDF.
# Coordinates: hundredths of a PDF point, page top-left origin, y down. One path per mark, keyed the way the engine numbers it.
#
# Writes: lib/q16-shapes.json   Question 16's marks + fraction bars (NY 2023 grade 3, page 9)
#         public/q16/page9.webp the whole page 9 with Question 16's marks and bars taken out (they are drawn as shapes on top)
#         lib/reel-shapes.json  the expressions in lib/reel.json + the "Can't tell" one (? x 3/6 = 15 x 1/6, with a blank to fill in)
#         lib/how-shapes.json   the line on /how (NY 2023 grade 8, page 12)
# Needs scikit-image + pypdfium2 + pillow, and the engine's own readings:
#   for d in ny2023g4 ny2023g5 ny2023g6 ny2023g8: python -m engine read <data>/$d.pdf > <reads>/$d.jsonl
#   usage: python web/scripts/trace-marks.py web <reads> [q16] [reel] [how]   (no names = all three)
import json, sys
from pathlib import Path
import numpy as np
import pypdfium2 as pdfium
from PIL import ImageDraw
from skimage.measure import approximate_polygon, find_contours

WEB, READS = Path(sys.argv[1]), Path(sys.argv[2])
DATA = Path.home() / "Hackathons/_data/forge"
SCALE = 48        # px per point while tracing
TOLERANCE = 0.45  # px at that scale: under a hundredth of a point
UNIT = 100
docs = {}


def doc(name):
    if name not in docs:
        path = WEB / "public/samples/ny2023-grade3-page9.pdf" if name == "p9" else DATA / f"{name}.pdf"
        docs[name] = pdfium.PdfDocument(path)
    return docs[name]


def contours(name, page_no, window):
    """Closed outlines of the ink inside window (x0, y0, x1, y1 in PDF points, y up), as arrays of page units."""
    page = doc(name)[page_no - 1]
    w, h = page.get_size()
    x0, y0, x1, y1 = window
    img = page.render(scale=SCALE, crop=(x0, y0, w - x1, h - y1)).to_pil().convert("L")
    ink = np.pad(1 - np.asarray(img, dtype=np.float32) / 255, 1)
    out = []
    for c in find_contours(ink, 0.5):
        if len(c) < 12:
            continue
        p = approximate_polygon(c, TOLERANCE)
        if len(p) < 4:
            continue
        xy = np.stack([(x0 + (p[:, 1] - 0.5) / SCALE), (h - y1) + (p[:, 0] - 0.5) / SCALE], axis=1)
        out.append(np.round(xy * UNIT).astype(int))
    return out, h


def to_d(polys):
    s = ""
    for p in polys:
        s += f"M{p[0][0]} {p[0][1]}"
        prev, run = p[0], []
        for q in p[1:-1]:
            dx, dy = q - prev
            if dx or dy:
                run.append(f"{dx}{'' if dy < 0 else ' '}{dy}")
            prev = q
        s += "l" + " ".join(run).replace(" -", "-") + "z"
    return s


def bounds(polys):
    a = np.concatenate(polys)
    return [int(a[:, 0].min()), int(a[:, 1].min()), int(a[:, 0].max()), int(a[:, 1].max())]


def assign(name, page_no, window, boxes):
    """boxes: {key: (x0,y0,x1,y1) points, y up}. Returns {key: polys}, leftovers (bars, root signs)."""
    polys, h = contours(name, page_no, window)
    got, left = {k: [] for k in boxes}, []
    for p in polys:
        b = bounds([p])
        cx, cy = (b[0] + b[2]) / 2 / UNIT, h - (b[1] + b[3]) / 2 / UNIT
        fits = [k for k, (x0, y0, x1, y1) in boxes.items() if x0 - 0.4 <= cx <= x1 + 0.4 and y0 - 0.4 <= cy <= y1 + 0.4
                and (b[2] - b[0]) / UNIT <= (x1 - x0) + 1.2]
        if fits:
            got[min(fits, key=lambda k: abs((boxes[k][0] + boxes[k][2]) / 2 - cx) + abs((boxes[k][1] + boxes[k][3]) / 2 - cy))].append(p)
        else:
            left.append(p)
    return got, left


def shape(polys):
    return {"box": bounds(polys), "d": to_d(polys)}


def write(path, obj):
    (WEB / path).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(path, (WEB / path).stat().st_size)


def q16():
    meta = json.loads((WEB / "lib/q16-marks.json").read_text())
    X0, Y0, X1, Y1 = meta["cropPdf"]
    s = meta["scale"]
    boxes = {m["id"]: (X0 + m["box"][0] / s, Y1 - m["box"][3] / s, X0 + m["box"][2] / s, Y1 - m["box"][1] / s) for m in meta["marks"]}
    window = (72.0, 312.0, 290.0, 503.0)
    got, left = assign("p9", 1, window, {k: b for k, b in boxes.items() if k != "stem"})
    sx0, sy0, sx1, sy1 = boxes["stem"]
    page = doc("p9")[0]
    w, h = page.get_size()
    stem = [p for p in left if sx0 * UNIT <= bounds([p])[0] and bounds([p])[2] <= sx1 * UNIT + 40 and (h - sy1) * UNIT <= bounds([p])[1] <= (h - sy0) * UNIT]
    ids = {id(p) for p in stem}
    bars = [p for p in left if id(p) not in ids]
    bars = [b for b in map(lambda p: bounds([p]), bars) if b[2] - b[0] > 400 and b[3] - b[1] < 200]
    assert len(bars) == 5, bars
    # the stem's words, so each can move on its own: a gap wider than 2.2 points starts a new word
    stem.sort(key=lambda p: bounds([p])[0])
    words, edge = [], None
    for p in stem:
        b = bounds([p])
        if edge is None or b[0] - edge > 220:
            words.append([])
            edge = b[2]
        words[-1].append(p)
        edge = max(edge, b[2])
    texts = "Which fraction is equivalent to".split()
    assert len(words) == len(texts), len(words)
    marks = [{"id": f"w{k}", "text": t, **shape(ps)} for k, (t, ps) in enumerate(zip(texts, words))]
    for m in meta["marks"]:
        if m["id"] != "stem":
            assert got[m["id"]], m["id"]
            marks.append({"id": m["id"], "text": m["text"], **shape(got[m["id"]])})
    write("lib/q16-shapes.json", {"source": meta["source"], "page": [round(w * UNIT), round(h * UNIT)], "marks": marks,
                                  "bars": sorted(bars, key=lambda b: (b[1], b[0]))})
    k = 4
    img = page.render(scale=k).to_pil().convert("RGB")
    d = ImageDraw.Draw(img)
    for x0, y0, x1, y1 in [m["box"] for m in marks] + bars:
        d.rectangle([x0 / UNIT * k - 3, y0 / UNIT * k - 3, x1 / UNIT * k + 3, y1 / UNIT * k + 3], fill=(255, 255, 255))
    img.save(WEB / "public/q16/page9.webp", quality=60, method=6)
    print("page9.webp", (WEB / "public/q16/page9.webp").stat().st_size)


def reel():
    data = json.loads((WEB / "lib/reel.json").read_text())
    out = {}
    for t in data["tiles"] + [data["cant"]]:
        rows = [json.loads(l) for l in (READS / f"{t['doc']}.jsonl").read_text().splitlines()]
        rows = [r for r in rows if r["page"] == t["page"]]
        if t["id"] == "cant-tell":
            rs = [r for r in rows if r["id"] == "p11-e1"]
            assert {r["status"] for r in rs} == {"cant_tell"}
        else:
            rs = [next(r for r in rows if r["speech"] == t["words"])]
            assert rs[0]["status"] == "ok"
        x0 = min(r["bbox"][0] for r in rs); y0 = min(r["bbox"][1] for r in rs)
        x1 = max(r["bbox"][2] for r in rs); y1 = max(r["bbox"][3] for r in rs)
        boxes = {g["i"]: tuple(g["bbox"]) for r in rs for g in r["glyphs"]}
        before = 37 if t["id"] == "cant-tell" else 0  # the blank the engine asks about stands before the math it read
        got, left = assign(t["doc"], t["page"], (x0 - 1.6 - before, y0 - 3, x1 + 1.6, y1 + 3), boxes)
        every = [p for ps in got.values() for p in ps] + left
        chars = {g["i"]: g["ch"] for r in rs for g in r["glyphs"]}
        entry = {"box": bounds(every), "marks": [{"i": i, "ch": chars[i], "d": to_d(ps)} for i, ps in got.items() if ps]}
        ask = [p for p in left if before and bounds([p])[2] < x0 * UNIT]
        left = [p for p in left if not any(p is a for a in ask)]
        if left:
            entry["rest"] = to_d(left)
        if ask:
            entry["ask"] = to_d(ask)
        out[t["id"]] = entry
    write("lib/reel-shapes.json", out)


def how():
    data = json.loads((WEB / "data/how-story.json").read_text())
    s = data["story"]
    x0, y0, x1, y1 = s["window"]
    got, left = assign(s["doc"], s["page"], (x0, y0, x1, y1), {m["i"]: tuple(m["bbox"]) for m in s["marks"]})
    _, h = contours(s["doc"], s["page"], (x0, y0, x0 + 1, y0 + 1))
    out = {"story": {"window": [round(x0 * UNIT), round((h - y1) * UNIT), round(x1 * UNIT), round((h - y0) * UNIT)],
                     "marks": {i: shape(ps) for i, ps in got.items() if ps}, "rest": [shape([p]) for p in left]}}
    missing = [m["i"] for m in s["marks"] if not got[m["i"]]]
    assert not missing, missing
    write("lib/how-shapes.json", out)


for part in sys.argv[3:] or ["q16", "reel", "how"]:
    {"q16": q16, "reel": reel, "how": how}[part]()
