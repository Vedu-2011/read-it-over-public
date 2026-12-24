"""DEV-3 real worksheets: run the engine, score it, show the worst cases, and count how common the problem is.

    ~/Hackathons/ForgeHacks/.venv/bin/python -m bench.worksheets_report     # rebuilds docs/evidence/WORKSHEETS.md

Inputs: the DEV-3 AI labels in bench/worksheets-dev3.jsonl (pages in bench/worksheets-dev3-pages.json) and the DEV-3 PDFs in
~/Hackathons/_data/forge/worksheets/dev3 (`python3 -m data.worksheets fetch` downloads them again). DEV-3 is practice data,
never a test result. This script refuses any FROZEN C document or frozen path: the engine never runs on FROZEN C.
Outputs: docs/evidence/WORKSHEETS.md, docs/evidence/worksheets.json and docs/evidence/worksheets/worst-NN.png.
"""
from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bench.normalize import normalize_speech
from bench.score import FROZEN_C_DOCS, SEED, frozen_path, match_readings, read_jsonl, score
from bench.worksheets_cases import draw_cases
from bench.worksheets_md import render
from data.audit_order import inspect
from data.pdf_tags import marked_glyphs
from data.spoken_tags import check as tag_check
from data.worksheets import DEV3, file_rows, rows as source_rows
from engine.dev.wording import tolerant
from engine.glyphs import read_pages
from engine.reader import ENGINE_MODE, read

REPO = Path(__file__).resolve().parents[1]
LABELS = REPO / "bench" / "worksheets-dev3.jsonl"
PAGES = REPO / "bench" / "worksheets-dev3-pages.json"
EVIDENCE = REPO / "docs" / "evidence"
OUT_MD = EVIDENCE / "WORKSHEETS.md"
OUT_JSON = EVIDENCE / "worksheets.json"
OUT_IMAGES = EVIDENCE / "worksheets"
BEFORE = EVIDENCE / "before-050"                       # the default engine's numbers before job 050, and after each step
CAUSES = REPO / "bench" / "worksheets-causes.json"     # what is left, sorted by hand
MODES = ("rules", "model")
STYLE = "over"          # labels say "3 over 4" or "three fourths"; the scorer's normaliser treats both the same
RESAMPLES = 2000
WORST = 10
HARD = ("fraction", "mixed number", "exponent", "root")
MARGIN = 1.0
FIELDS = ("labels", "found", "right", "right_wording", "wrong_ok", "wrong_real", "cant_tell", "missed")


# ------------------------------------------------------------------ inputs

def load_inputs() -> tuple[list[dict], list[dict]]:
    labels = read_jsonl(LABELS, label=True, frozen=False)
    pages = json.loads(PAGES.read_text())
    docs = {label["doc"] for label in labels} | {page["doc"] for page in pages}
    listed = {doc.lower() for doc, row in file_rows().items() if row.get("split") == "dev3"}
    bad = sorted(d for d in docs if d.lower() in FROZEN_C_DOCS or d.lower() not in listed
                 or frozen_path(DEV3 / f"{d}.pdf"))
    if bad or any(label.get("split") != "dev3" for label in labels):
        raise SystemExit(f"refusing: not DEV-3 in data/worksheets-files.csv ({bad})")
    return labels, pages


def run_engine(pages: list[dict], mode: str) -> list[dict]:
    by_doc = defaultdict(set)
    for page in pages:
        by_doc[page["doc"]].add(page["page"])
    readings = []
    for doc in sorted(by_doc):
        pdf = (DEV3 / f"{doc}.pdf").read_bytes()
        readings += read(pdf, doc=doc, pages=sorted(by_doc[doc]), fraction_style=STYLE, mode=mode)
    return [{**r, "glyphs": [], "tree": None, "mathml": None} for r in readings]


# ------------------------------------------------------------------ scoring

def loose(speech: str) -> str:
    """engine/dev/wording.tolerant plus two equivalences I added AFTER seeing the DEV-3 output, applied to labels and engine
    alike: the DEV-3 AI labels say "three times open parenthesis" and "negative two" where the page prints 3(...) and -2,
    and the contract's spoken style says neither (it reads a minus sign "minus" and adds no "times")."""
    text = re.sub(r"\btimes open parenthesis\b", "open parenthesis", tolerant(speech))
    text = re.sub(r"\bnegative\b", "minus", text)
    return " ".join(re.sub(r"\bpositive\b", "plus", text).split())


def outcomes(labels: list[dict], readings: list[dict], rule: str = "old") -> tuple[list[dict], list[dict]]:
    """One row per label (what the engine did with it) and the readings that matched no label.
    rule "same": boxes rebuilt with one letter-height rule (bench/same_height.py; rows need with_same_height first)."""
    if rule == "same":
        from bench.same_height import may_pair, same_box
        matched, _ = match_readings(labels, readings, box_of=same_box, may_pair=may_pair)
    else:
        matched, _ = match_readings(labels, readings)
    used = set(matched.values())
    rows = []
    for i, label in enumerate(labels):
        got = readings[matched[i]] if i in matched else None
        answered = got is not None and got["status"] == "ok"
        exact = answered and normalize_speech(got["speech"]) == normalize_speech(label["speech"])
        wording = answered and not exact and loose(got["speech"]) == loose(label["speech"])
        result = ("missed" if got is None else "cant_tell" if not answered else "right" if exact else "wrong_ok")
        rows.append({"label": label, "reading": got, "result": result, "wording_only": wording})
    extras = [r for j, r in enumerate(readings) if j not in used]
    return rows, extras


def counts(rows: list[dict]) -> dict:
    c = Counter(row["result"] for row in rows)
    wording = sum(row["wording_only"] for row in rows)
    return {"labels": len(rows), "found": len(rows) - c["missed"], "right": c["right"], "right_wording": c["right"] + wording,
            "wrong_ok": c["wrong_ok"], "wrong_real": c["wrong_ok"] - wording, "cant_tell": c["cant_tell"],
            "missed": c["missed"]}


RATES = {  # name: (numerator field, denominator field)
    "found": ("found", "labels"), "right": ("right", "labels"), "right_wording": ("right_wording", "labels"),
    "wrong_ok": ("wrong_ok", "labels"), "wrong_real": ("wrong_real", "labels"),
    "cant_tell": ("cant_tell", "labels"), "right_of_answered": ("right", "answered"),
}


def rate(total: dict, name: str, rates: dict = RATES):
    top, bottom = rates[name]
    denominator = total["right"] + total["wrong_ok"] if bottom == "answered" else total[bottom]
    return total[top] / denominator if denominator else None


def add(parts: list[dict]) -> dict:
    return {f: sum(p[f] for p in parts) for f in FIELDS}


def intervals(by_doc: dict[str, dict], rates: dict = RATES) -> dict:
    """Document-grouped bootstrap (same seed and resample count as bench.score): whole documents are redrawn."""
    docs = sorted(d for d, c in by_doc.items() if c["labels"])
    rng = random.Random(SEED)
    draws = [add([by_doc[d] for d in rng.choices(docs, k=len(docs))]) for _ in range(RESAMPLES)]
    total = add([by_doc[d] for d in docs])
    out = {}
    for name in rates:
        values = sorted(v for v in (rate(d, name, rates) for d in draws) if v is not None)
        ci = [values[int(.025 * (len(values) - 1))], values[int(.975 * (len(values) - 1))]] if values else None
        out[name] = {"estimate": rate(total, name, rates), "ci95": ci}
    return out


def unmapped(labels, pages) -> dict[str, int]:
    """Per document: labels whose box holds a glyph the engine's glyph reader returns with no character."""
    by_doc = defaultdict(set)
    for page in pages:
        by_doc[page["doc"]].add(page["page"])
    out = Counter()
    for doc in sorted(by_doc):
        glyphs = {p.page: p.glyphs for p in read_pages((DEV3 / f"{doc}.pdf").read_bytes(), sorted(by_doc[doc]))}
        for label in (lb for lb in labels if lb["doc"] == doc):
            if any(g.ch is None and centre_inside(g.bbox, label["bbox"]) for g in glyphs.get(label["page"], ())):
                out[doc] += 1
    return dict(out)


def score_mode(labels, pages, mode):
    readings = run_engine(pages, mode)
    rows, extras = outcomes(labels, readings)
    docs = sorted({p["doc"] for p in pages})
    by_doc = {d: counts([r for r in rows if r["label"]["doc"] == d]) for d in docs}
    page_info = {(p["doc"], p["page"]): p for p in pages}
    no_math = sum(1 for r in extras if page_info[(r["doc"], r["page"])]["labels"] == 0)
    capped = sum(1 for r in extras if page_info[(r["doc"], r["page"])]["more"])
    return {"mode": mode, "readings": len(readings), "rows": rows, "by_doc": by_doc, "total": add(by_doc.values()),
            "intervals": intervals(by_doc), "official": score(labels, readings, resamples=RESAMPLES),
            "extras": {"all": len(extras), "on_pages_with_no_math": no_math, "on_capped_pages": capped,
                       "other": len(extras) - no_math - capped}}


# ------------------------------------------------------------------ how common: PDF tags and the detector

def centre_inside(box, outer, margin=MARGIN):
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return outer[0] - margin <= x <= outer[2] + margin and outer[1] - margin <= y <= outer[3] + margin


def labels_without_text(labels, by_doc) -> list[dict]:
    """Labels with no text character inside their box: the math is a picture or vector paths, so text tools see nothing."""
    out = []
    for doc in sorted(by_doc):
        content = marked_glyphs((DEV3 / f"{doc}.pdf").read_bytes(), by_doc[doc])
        for label in (lb for lb in labels if lb["doc"] == doc):
            glyphs = content.glyphs.get(label["page"], ())
            if not any(g["ch"].strip() and centre_inside(g["bbox"], label["bbox"]) for g in glyphs):
                out.append(label)
    return out


def detector(labels, pages):
    by_doc = defaultdict(set)
    for page in pages:
        by_doc[page["doc"]].add(page["page"])
    found = []
    for doc in sorted(by_doc):
        for expr in inspect((DEV3 / f"{doc}.pdf").read_bytes(), by_doc[doc]):
            found.append({"doc": doc, "page": expr.page, "box": list(expr.box), "kind": expr.kind, "alt": expr.alt})
    seen = Counter()
    for label in labels:
        hits = [e for e in found if (e["doc"], e["page"]) == (label["doc"], label["page"])
                and centre_inside(e["box"], label["bbox"])]
        seen[(label["kind"], bool(hits))] += 1
    on_label = sum(any((e["doc"], e["page"]) == (lb["doc"], lb["page"]) and centre_inside(e["box"], lb["bbox"])
                       for lb in labels) for e in found)
    kinds = sorted({k for k, _ in seen})
    no_text = labels_without_text(labels, by_doc)
    return {"candidates": len(found), "candidate_kinds": dict(Counter(e["kind"] for e in found)),
            "candidates_with_alt": sum(e["alt"] for e in found), "candidates_on_a_label": on_label,
            "labels_no_text": len(no_text), "labels_no_text_by_doc": dict(Counter(lb["doc"] for lb in no_text)),
            "labels_seen_by_kind": {k: {"seen": seen[(k, True)], "labels": seen[(k, True)] + seen[(k, False)]}
                                    for k in kinds}}


def tags(labels):
    rows = tag_check(labels, DEV3)
    tagged = {r["doc"]: r["tagged_pdf"] for r in rows}
    return {"labels": len(rows), "in_tagged_pdfs": sum(r["tagged_pdf"] for r in rows),
            "status": dict(Counter(r["status"] for r in rows)), "tagged_docs": tagged,
            "spoken": [{k: r[k] for k in ("doc", "page", "id", "tag_text")} for r in rows if r["status"] == "spoken"]}


# ------------------------------------------------------------------ report

def worst_cases(result: dict) -> list[dict]:
    """Real wrong-with-ok first (most confident first), then misses and can't tells of the hard kinds, then of any kind
    (one per page). Wording-only differences are not counted as worst cases."""
    rows = result["rows"]
    wrong = sorted((r for r in rows if r["result"] == "wrong_ok" and not r["wording_only"]),
                   key=lambda r: (-r["reading"]["confidence"], r["label"]["doc"], r["label"]["page"], r["label"]["id"]))
    picked, pages = list(wrong), set()
    passes = [("missed", HARD), ("cant_tell", HARD), ("missed", None), ("cant_tell", None)]
    for wanted, kinds in passes:   # misses and can't tells: one picture per page, so ten slots show ten problems
        for r in rows:
            where = (r["label"]["doc"], r["label"]["page"])
            if r["result"] == wanted and (kinds is None or r["label"]["kind"] in kinds) and where not in pages:
                picked.append(r)
                pages.add(where)
    return picked[:WORST]


def wrong_ok_rows(results) -> list[dict]:
    out = []
    for result in results:
        for r in result["rows"]:
            if r["result"] == "wrong_ok":
                lb, rd = r["label"], r["reading"]
                out.append({"mode": result["mode"], "doc": lb["doc"], "page": lb["page"], "label_id": lb["id"],
                            "kind": lb["kind"], "label": lb["speech"], "engine": rd["speech"],
                            "confidence": rd["confidence"], "wording_only": r["wording_only"],
                            "engine_bbox": rd["bbox"]})
    return out


def main():
    labels, pages = load_inputs()
    with ProcessPoolExecutor(4) as pool:                # five parts that don't need each other
        scored = [pool.submit(score_mode, labels, pages, mode) for mode in MODES]
        found, tagged, no_character = (pool.submit(detector, labels, pages), pool.submit(tags, labels),
                                       pool.submit(unmapped, labels, pages))
        results = [job.result() for job in scored]
        how_common = {"tags": tagged.result(), "detector": found.result()}
        no_character = no_character.result()
    default = next(r for r in results if r["mode"] == ENGINE_MODE)
    cases = worst_cases(default)
    images = draw_cases(cases, DEV3, OUT_IMAGES)
    meta = file_rows()
    publishers = {row["doc"]: row["publisher"] for row in source_rows()}
    data = {"labels": len(labels), "pages": len(pages), "docs": len({p["doc"] for p in pages}),
            "fraction_style": STYLE, "seed": SEED, "resamples": RESAMPLES, "default_mode": ENGINE_MODE,
            "modes": {r["mode"]: {k: v for k, v in r.items() if k != "rows"} for r in results},
            "wrong_ok": wrong_ok_rows(results), "worst": [str(p.relative_to(REPO)) for p in images if p is not None],
            "labels_with_unmapped_glyphs": no_character,
            "boxes_fixed": [f"{lb['doc']} page {lb['page']} {lb['id']}" for lb in labels if lb.get("box_fixed")],
            "how_common": how_common}
    before = json.loads((BEFORE / "worksheets.json").read_text())["modes"][ENGINE_MODE]
    extra = {"before": before, "steps": json.loads((BEFORE / "steps.json").read_text()), "causes": json.loads(CAUSES.read_text())}
    OUT_JSON.write_text(json.dumps(data, indent=1, default=str) + "\n")
    OUT_MD.write_text(render({**data, **extra}, results, cases, images, meta, publishers, pages, REPO))
    print(json.dumps({m: data["modes"][m]["total"] for m in data["modes"]}))


if __name__ == "__main__":
    main()
