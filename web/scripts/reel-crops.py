# Cuts real expressions out of released, non-frozen state tests (NY 2023, MA 2021) for the home page tiles and the
# "Can't tell" step. Words come from the engine's own reading (python -m engine read); "stored" is the file's text
# for the same marks in the order the file stores them.
# usage (from the ForgeHacks home folder): PYTHONPATH=. .venv/bin/python <site>/web/scripts/reel-crops.py <site>/web /tmp/fh2-reads
import json, sys
from pathlib import Path
import pypdfium2 as pdfium
from engine.glyphs import read_pages

web, reads = Path(sys.argv[1]), Path(sys.argv[2])
DATA = Path.home() / "Hackathons/_data/forge"
SCALE = 5
PICKS = [  # doc, reading ids (joined into one crop), label
    ("ny2023g5", ["p10-e4"], "New York 2023, grade 5"),
    ("ny2023g8", ["p9-e4"], "New York 2023, grade 8"),
    ("ny2023g8", ["p33-e1"], "New York 2023, grade 8"),
    ("ma2021g8", ["p6-e1"], "Massachusetts 2021, grade 8"),
    ("ny2023g8", ["p12-e2"], "New York 2023, grade 8"),
    ("ny2023g5", ["p21-e3"], "New York 2023, grade 5"),
    ("ny2023g6", ["p10-e1"], "New York 2023, grade 6"),
    ("ny2023g8", ["p11-e2"], "New York 2023, grade 8"),
]
CANT = ("ma2021g8", ["p29-e4", "p29-e5"], "Massachusetts 2021, grade 8 reference sheet")

docs = {}
def doc(name):
    if name not in docs:
        b = (DATA / f"{name}.pdf").read_bytes()
        docs[name] = (b, pdfium.PdfDocument(b), read_pages(b))
    return docs[name]

def readings(name):
    return {r["id"]: r for r in map(json.loads, (reads / f"{name}.jsonl").read_text().splitlines())}

def cut(name, ids, label, slug):
    rs = readings(name)
    picked = [rs[i] for i in ids]
    pno = int(ids[0].split("-")[0][1:])
    b, pdf, pages = doc(name)
    x0 = min(r["bbox"][0] for r in picked); y0 = min(r["bbox"][1] for r in picked)
    x1 = max(r["bbox"][2] for r in picked); y1 = max(r["bbox"][3] for r in picked)
    pc = pages[pno - 1]
    inside = [g for g in pc.glyphs if g.ch and x0 - 0.5 <= (g.bbox[0] + g.bbox[2]) / 2 <= x1 + 0.5
              and y0 - 0.5 <= (g.bbox[1] + g.bbox[3]) / 2 <= y1 + 0.5]
    inside.sort(key=lambda g: g.i)
    stored, prev = "", None
    for g in inside:
        if not g.ch.strip():
            continue
        h = max(g.bbox[3] - g.bbox[1], 1)
        joined = prev is not None and abs(g.bbox[1] - prev.bbox[1]) < 0.3 * h and 0 <= g.bbox[0] - prev.bbox[2] < 0.15 * h
        stored += ("" if joined or prev is None else " ") + g.ch
        prev = g
    pad = 7
    page = pdf[pno - 1]
    H = page.get_height()
    img = page.render(scale=SCALE).to_pil().convert("RGB")
    side = 1.5
    box = (round((x0 - side) * SCALE), round((H - y1 - pad) * SCALE), round((x1 + side) * SCALE), round((H - y0 + pad) * SCALE))
    crop = img.crop(box)
    crop.save(web / f"public/reel/{slug}.png", optimize=True)
    return {"id": slug, "doc": name, "page": pno, "label": label, "status": [r["status"] for r in picked],
            "why": [r.get("why") for r in picked], "words": " ".join(r["speech"] for r in picked),
            "stored": stored, "size": list(crop.size)}

out = {"source": "engine read on released non-frozen tests; crops rendered from the same PDFs", "tiles": [], "cant": None}
for k, (name, ids, label) in enumerate(PICKS):
    out["tiles"].append(cut(name, ids, label, f"{name}-{ids[0]}"))
out["cant"] = cut(*CANT, "cant-tell")
(web / "lib/reel.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for t in out["tiles"] + [out["cant"]]:
    print(t["id"], t["size"], "|", t["stored"], "|", t["words"], t["status"])
