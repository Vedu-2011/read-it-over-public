# Real data for the /how page, straight from the engine. Nothing here is drawn by hand.
#   1. The scroll story: New York 2023 grade 8, page 12, Question 20, choice A (y = -9/5 x - 5).
#      Every mark on that part of the page with its stored position, the trained finder's score for it, the reading the
#      rules build, the checker's answer for a wrong tree (top and bottom swapped), and the Formula tag in the fixed PDF.
#   2. New York's missing letters: how many letters store their two halves the wrong way round (counted by reading
#      every page with and without the engine's fix in engine/fonts.py), and one line before and after.
# Only released, non-frozen files are opened (NY 2023). Writes web/data/how-story.json and web/public/how/*.png.
# usage (from the site worktree root): ~/Hackathons/ForgeHacks/.venv/bin/python web/scripts/how-story.py
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import pypdfium2 as pdfium
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import engine.fonts as fonts  # noqa: E402
from engine import read  # noqa: E402
from engine.check import check  # noqa: E402
from engine.finder import PageTokens, default_finder  # noqa: E402
from engine.fix import fix  # noqa: E402
from engine.glyphs import read_pages  # noqa: E402
from engine.rules import Box, PageMath  # noqa: E402

DATA = Path.home() / "Hackathons/_data/forge"
WEB = ROOT / "web"
OUT_JSON = WEB / "data/how-story.json"
OUT_IMG = WEB / "public/how"
SCALE = 4  # crop pixels per PDF point

STORY_DOC, STORY_PAGE, STORY_ID = "ny2023g8", 12, "p12-e3"
STORY_WINDOW = (70.0, 172.0, 360.0, 231.2)  # x0, y0, x1, y1 in PDF points: the question line and choice A
LETTER_DOC, LETTER_PAGE, LETTER_BAND = "ny2023g6", 14, (705.0, 740.0)  # "What is the value of the expression 5b + c³ ..."
NY_2023 = [f"ny2023g{g}" for g in range(3, 9)]


def r1(v: float) -> float:
    return round(float(v), 1)


def crop(pdf: pdfium.PdfDocument, page_no: int, box: tuple[float, float, float, float], name: str) -> dict:
    page = pdf[page_no - 1]
    _, height = page.get_size()
    x0, y0, x1, y1 = box
    img = page.render(scale=SCALE, crop=(x0, y0, page.get_size()[0] - x1, height - y1)).to_pil()
    OUT_IMG.mkdir(parents=True, exist_ok=True)
    img.save(OUT_IMG / f"{name}.png", optimize=True)
    return {"src": f"/how/{name}.png", "w": img.width, "h": img.height}


def inside(b, win) -> bool:
    return b[0] >= win[0] - 1 and b[2] <= win[2] + 1 and b[1] >= win[1] - 1 and b[3] <= win[3] + 1


def formula_tags(fixed: bytes, page_no: int) -> list[dict]:
    """Formula structure elements on one page of the fixed PDF: their /Alt and marked-content ids."""
    reader = PdfReader(io.BytesIO(fixed))
    target = reader.pages[page_no - 1].indirect_reference
    out = []

    def walk(node):
        node = node.get_object()
        if isinstance(node, list):
            for k in node:
                walk(k)
            return
        if not hasattr(node, "get"):
            return
        if node.get("/S") == "/Formula":
            pg = node.get("/Pg")
            if pg is None or pg.idnum == target.idnum:
                kids = node.get("/K")
                kids = kids if isinstance(kids, list) else [kids]
                out.append({"alt": str(node.get("/Alt")), "mcids": [int(k) for k in kids if isinstance(k, int)]})
        k = node.get("/K")
        if k is not None and not isinstance(k, int):
            walk(k)

    walk(reader.trailer["/Root"]["/StructTreeRoot"])
    return out


def story() -> dict:
    data = (DATA / f"{STORY_DOC}.pdf").read_bytes()
    page = read_pages(data, [STORY_PAGE])[0]
    readings = read(data, doc=STORY_DOC)
    reading = next(r for r in readings if r["page"] == STORY_PAGE and r["id"] == STORY_ID)
    ids = [g["i"] for g in reading["glyphs"]]

    pt = PageTokens(PageMath(page))
    model = default_finder()
    probs = model.probs(*pt.features())
    score = {}
    for tok, p in zip(pt.tokens, probs):
        for i in tok.glyphs:
            score[i] = round(float(p), 3)

    marks = [{"i": g.i, "ch": g.ch, "bbox": [r1(v) for v in g.bbox], "score": score.get(g.i), "math": g.i in ids}
             for g in page.glyphs if g.ch and g.ch.strip() and inside(g.bbox, STORY_WINDOW)]
    frac = next(n for n in reading["tree"]["c"] if n["t"] == "frac")
    bars = [{"k": k, "bbox": [r1(v) for v in ln.bbox]} for k, ln in enumerate(page.lines)
            if ln.visible and inside(ln.bbox, STORY_WINDOW) and ln.kind == "hbar"]

    # The checker on the real tree, then on a wrong one: same marks, top and bottom of the fraction swapped.
    box = Box(*reading["bbox"])
    good = check(page, ids, [frac["line"]], reading["tree"], box)
    wrong_tree = json.loads(json.dumps(reading["tree"]))
    wf = next(n for n in wrong_tree["c"] if n["t"] == "frac")
    wf["n"], wf["d"] = wf["d"], wf["n"]
    bad = check(page, ids, [frac["line"]], wrong_tree, box)

    fixed, report = fix(data, readings, {})
    tags = formula_tags(fixed, STORY_PAGE)
    tag = next(t for t in tags if t["alt"] == reading["speech"])

    pdf = pdfium.PdfDocument(data)
    tp = pdf[STORY_PAGE - 1].get_textpage()
    x0, y0, x1, y1 = reading["bbox"]
    pdfium_text = tp.get_text_bounded(left=x0 - 1, bottom=y0 - 1, right=x1 + 1, top=y1 + 1)
    return {
        "source": "New York State Education Department, 2023 Grade 8 Mathematics Test, released questions, page 12, Question 20, choice A",
        "doc": STORY_DOC, "page": STORY_PAGE, "id": STORY_ID,
        "window": list(STORY_WINDOW),
        "image": crop(pdf, STORY_PAGE, STORY_WINDOW, "q20-window"),
        "marks": marks,
        "bars": bars,
        "finderCut": model.cut,
        "expr": {"glyphs": ids, "bbox": reading["bbox"], "tree": reading["tree"], "speech": reading["speech"],
                 "mathml": reading["mathml"], "status": reading["status"],
                 "stored": "".join(g["ch"] for g in reading["glyphs"]), "pdfiumText": pdfium_text},
        "check": {"good": {"status": good.status, "problems": good.problems, "speech": good.speech},
                  "wrong": {"status": bad.status, "why": bad.why, "problems": bad.problems, "speech": bad.speech}},
        "fixed": {"alt": tag["alt"], "mcids": tag["mcids"], "formulasOnPage": len(tags),
                  "formulasInFile": len(report["formulas_written"])},
    }


def _no_swap(token: bytes) -> str:
    """engine/fonts.py _styled without the fix: what any reader that trusts the file gets."""
    raw = bytes.fromhex(re.sub(rb"\s", b"", token).decode("ascii"))
    try:
        return raw.decode("utf-16-be")
    except UnicodeDecodeError:
        return ""


def _pdfium_empty(data: bytes, changed: list) -> int:
    """How many of these letters PDFium (the PDF engine inside Chrome) copies out as nothing, asked at each letter's own box.
    The same query finds every ordinary letter on a page (checked on NY 2023 grade 8: 4475 of 4475)."""
    pdf = pdfium.PdfDocument(data)
    pages: dict = {}
    empty = 0
    for page_no, g in changed:
        tp = pages.setdefault(page_no, pdf[page_no - 1].get_textpage())
        x0, y0, x1, y1 = g.bbox
        empty += not tp.get_text_bounded(left=x0 + 0.2, bottom=y0 + 0.2, right=x1 - 0.2, top=y1 - 0.2).strip()
    return empty


def letters() -> dict:
    fixed_fn = fonts._styled
    per_file, total, pages, pi, pdfium_empty = [], 0, 0, 0, 0
    for name in NY_2023:
        data = (DATA / f"{name}.pdf").read_bytes()
        after = read_pages(data)
        fonts._styled = _no_swap
        try:
            before = read_pages(data)
        finally:
            fonts._styled = fixed_fn
        changed = [(pa.page, ga) for pa, pb in zip(after, before) for ga, gb in zip(pa.glyphs, pb.glyphs) if ga.ch != gb.ch]
        pi += sum(ga.ch == "\u03c0" for _, ga in changed)
        pdfium_empty += _pdfium_empty(data, changed)
        n_pages = len({p for p, _ in changed})
        per_file.append({"doc": name, "letters": len(changed), "pages": n_pages})
        total += len(changed)
        pages += n_pages
    if not total:   # the engine moved the place the fix lives in: never write "0 letters" onto the site
        raise SystemExit("how-story.py: turning the swapped-halves fix off changed nothing; fonts._styled is not the place any more")

    data = (DATA / f"{LETTER_DOC}.pdf").read_bytes()
    after = read_pages(data, [LETTER_PAGE])[0]
    lo, hi = LETTER_BAND
    band_x0 = 60.0  # leave out the question number in the margin, the same cut PDFium gets below
    marks = sorted((g for g in after.glyphs if g.ch and g.bbox[0] >= band_x0 and lo <= (g.bbox[1] + g.bbox[3]) / 2 <= hi),
                   key=lambda g: g.bbox[0])
    body = max(g.size for g in marks)
    parts: list[dict] = []   # runs of text; "sup" = a small raised mark (the 3 in c³), as the page draws it
    last = None
    for g in marks:
        sup = g.size < 0.8 * body
        text = g.ch
        if last is not None and g.bbox[0] - last > 1.5 and g.ch != " " and parts and not parts[-1]["t"].endswith(" ") and not sup:
            text = " " + text
        if parts and parts[-1]["sup"] == sup:
            parts[-1]["t"] += text
        else:
            parts.append({"t": text, "sup": sup})
        last = g.bbox[2]
    for prt in parts:
        prt["t"] = re.sub(r"\s+", " ", prt["t"])
    words = "".join(prt["t"] for prt in parts)
    pdf = pdfium.PdfDocument(data)
    band = (band_x0, lo, 560.0, hi)
    pdfium_text = pdf[LETTER_PAGE - 1].get_textpage().get_text_bounded(left=band[0], bottom=lo, right=band[2], top=hi)
    x_max = max(g.bbox[2] for g in marks) + 8
    return {
        "total": total, "pages": pages, "pi": pi, "pdfiumEmpty": pdfium_empty, "files": per_file,
        "line": {
            "source": "New York State Education Department, 2023 Grade 6 Mathematics Test, released questions, page 14",
            "image": crop(pdf, LETTER_PAGE, (min(g.bbox[0] for g in marks) - 8, lo, x_max, hi), "letters-line"),
            "before": re.sub(r"\s+", " ", pdfium_text).strip(),
            "beforeTool": f"PDFium {str(pdfium.PDFIUM_INFO).split('@')[0].split('.')[0]} (the PDF engine inside Chrome), through pypdfium2",
            "after": words.strip(),
            "afterParts": parts,
        },
    }


def main() -> None:
    out = {"story": story(), "letters": letters()}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    s, lt = out["story"], out["letters"]
    print("story:", s["expr"]["stored"], "->", s["expr"]["speech"], "| wrong:", s["check"]["wrong"]["status"], s["check"]["wrong"]["problems"])
    print("tag:", s["fixed"])
    print("letters:", lt["total"], "on", lt["pages"], "pages |", lt["line"]["before"], "=>", lt["line"]["after"])


if __name__ == "__main__":
    main()
