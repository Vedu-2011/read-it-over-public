# Traces the real printed marks on released, non-frozen test pages into SVG paths, so the site can draw them huge and sharp.
# Nothing is redrawn or swapped for a font: each path is the outline of the ink PDFium renders from the PDF.
# Coordinates: hundredths of a PDF point, page top-left origin, y down. One path per mark, keyed the way the engine numbers it.
#
# Writes: lib/q16-shapes.json   Question 16's marks + fraction bars (NY 2023 grade 3, page 9)
#         lib/how-shapes.json   the line on /how (NY 2023 grade 8, page 12)
# Needs scikit-image + pypdfium2.
#   usage: python web/scripts/trace-marks.py web [q16] [how]   (no names = both)
import json, sys
from pathlib import Path
import numpy as np
import pypdfium2 as pdfium
from skimage.measure import approximate_polygon, find_contours

WEB = Path(sys.argv[1])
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


for part in sys.argv[2:] or ["q16", "how"]:
    {"q16": q16, "how": how}[part]()
