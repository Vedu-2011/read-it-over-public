"""DEV-4 labels: snap each AI pass, compare the two passes, build the settled file and lock it. Lane fh9, job 030.

    python3 -m bench.dev4_labels snap 1|2      labels/passN-drawn.jsonl -> labels/passN.jsonl (snapped, PDF user space)
    python3 -m bench.dev4_labels agree         labels/pass1.jsonl vs pass2.jsonl -> labels/disagreements.jsonl + counts
    python3 -m bench.dev4_labels final         agreed pairs + labels/settled.jsonl -> bench/dev4.jsonl, bench/dev4-pages.json,
                                               bench/dev4-labels.sha256

Boxes are drawn on the page pictures, whose grid counts from the bottom-left of the VISIBLE page (the CropBox), and
bench/snap_boxes.py works in the same frame. The engine works in PDF user space, so after snapping every box is moved by
the CropBox corner (13.536, 13.464 points on im-summer6; 0 on every other DEV-4 page). Glyph positions only; this never
reads which characters are on the page, and never runs the engine. Refuses any frozen path.
"""
import hashlib
import json
import sys
from pathlib import Path

from bench.label_agree import compare, loose
from bench.normalize import normalize_speech
from bench.score import FROZEN_C_DOCS, frozen_path, match_readings

WS4 = Path.home() / "Hackathons" / "_data" / "forge" / "worksheets4"
LABELS = WS4 / "labels"
REPO = Path(__file__).resolve().parents[1]
FINAL = REPO / "bench" / "dev4.jsonl"
PAGES = REPO / "bench" / "dev4-pages.json"
LOCK = REPO / "bench" / "dev4-labels.sha256"


def read(path: Path) -> list[dict]:
    if frozen_path(path):
        raise SystemExit(f"refusing a frozen path: {path}")
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def pdf_path(doc: str) -> Path:
    """A DEV-4 file by name, refusing any name that is frozen or points outside the worksheets4 folder."""
    path = WS4 / f"{doc}.pdf"
    if doc.lower() in FROZEN_C_DOCS or frozen_path(path) or path.resolve().parent != WS4.resolve():
        raise SystemExit(f"refusing a document outside DEV-4: {doc}")
    return path


def write(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def corner(pdf, page: int) -> tuple[float, float]:
    """Bottom-left corner of the visible page (CropBox, else MediaBox) in PDF user space."""
    p = pdf[page - 1]
    for key in ("CropBox", "MediaBox"):
        kind, value = pdf.xref_get_key(p.xref, key)
        if kind == "array":
            x0, y0, x1, y1 = (float(v) for v in value.strip("[]").split())
            return min(x0, x1), min(y0, y1)
    return 0.0, 0.0


def snap(n: str) -> None:
    import pymupdf
    from bench.snap_boxes import glyph_boxes, rule_boxes, snap as snap_box
    # Glyph heights from the font size, not the font's ascent and descent: Word's math fonts (Cambria Math) report
    # glyph boxes 4 times taller than the ink, which made snapped boxes far taller than the boxes drawn on the pictures.
    pymupdf.TOOLS.set_small_glyph_heights(True)
    rows = read(LABELS / f"pass{n}-drawn.jsonl")
    cache, moved, shifted = {}, 0, 0
    for row in rows:
        key = (row["doc"], int(row["page"]))
        if key not in cache:
            with pymupdf.open(pdf_path(row["doc"])) as pdf:
                page = pdf[key[1] - 1]
                cache[key] = (glyph_boxes(page), rule_boxes(page), corner(pdf, key[1]))
        glyphs, rules, (dx, dy) = cache[key]
        drawn = [float(v) for v in row["bbox_drawn"]]
        # A single glyph more than twice as tall or wide as the whole drawn box is not ink of this expression (one
        # glyph on im-summer6 p12 reports a 131-point box), so it never stretches a label.
        fits = [g for g in glyphs if g[3] - g[1] <= 2 * (drawn[3] - drawn[1]) and g[2] - g[0] <= 2 * (drawn[2] - drawn[0])]
        box = snap_box(drawn, fits, rules)
        moved += box != drawn
        if dx or dy:
            shifted += 1
            box = [round(box[0] + dx, 1), round(box[1] + dy, 1), round(box[2] + dx, 1), round(box[3] + dy, 1)]
            row["bbox_drawn_frame"] = "visible page (add the CropBox corner for PDF user space)"
        row["bbox"] = box
    write(LABELS / f"pass{n}.jsonl", rows)
    print(f"pass {n}: {len(rows)} labels, {moved} snapped to glyphs, {shifted} moved by the CropBox corner")


def agree() -> None:
    first, second = read(LABELS / "pass1.jsonl"), read(LABELS / "pass2.jsonl")
    counts, disagreements = compare(first, second)
    write(LABELS / "disagreements.jsonl", disagreements)
    (LABELS / "agreement.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(json.dumps(counts))


def final() -> None:
    """Full agreements keep labeler 1's row. Every disagreement (labels/disagreements.jsonl, line n counted from 1) takes the
    settler's line in labels/settled.jsonl: {"n": n, "decision": "pass1"|"pass2"|"rewrite"|"drop", and for rewrite
    "base": "pass1"|"pass2" (whose box) plus any of "speech", "kind", "detail"}."""
    first, second = read(LABELS / "pass1.jsonl"), read(LABELS / "pass2.jsonl")
    disagreements = read(LABELS / "disagreements.jsonl")
    decisions = {d["n"]: d for d in read(LABELS / "settled.jsonl")}
    if compare(first, second)[1] != disagreements:      # decisions are matched by line number, so the list must be current
        raise SystemExit("labels/disagreements.jsonl is out of date: run agree again and settle the new list")
    missing = sorted(set(range(1, len(disagreements) + 1)) - set(decisions))
    extra = sorted(set(decisions) - set(range(1, len(disagreements) + 1)))
    if missing or extra:
        raise SystemExit(f"settler decisions do not line up: none for {missing}, no disagreement for {extra}")
    out = []
    for doc, page in sorted({(r["doc"], r["page"]) for r in first + second}):
        a = [r for r in first if (r["doc"], r["page"]) == (doc, page)]
        b = [r for r in second if (r["doc"], r["page"]) == (doc, page)]
        pairs, _ = match_readings(a, b)
        for i, j in pairs.items():
            if a[i]["kind"] == b[j]["kind"] and loose(a[i]["speech"]) == loose(b[j]["speech"]):
                out.append({**a[i], "settled": "both agree"})
    for n, item in enumerate(disagreements, 1):
        d = decisions[n]
        if d["decision"] == "drop":
            continue
        source = d["base"] if d["decision"] == "rewrite" else d["decision"]
        if source not in item:
            raise SystemExit(f"disagreement {n} has no {source} row")
        row = dict(item[source])
        if d["decision"] == "rewrite":
            row.update({k: d[k] for k in ("speech", "kind", "detail") if k in d})
        row["settled"] = f"third session: {d['decision']}" + (f" ({source} box)" if d["decision"] == "rewrite" else "")
        out.append(row)
    out.sort(key=lambda r: (r["doc"], r["page"], -r["bbox"][3], r["bbox"][0]))
    counter, rows = {}, []
    for r in out:
        k = counter[(r["doc"], r["page"])] = counter.get((r["doc"], r["page"]), 0) + 1
        rows.append({**r, "id": f"p{r['page']}-e{k}", "labeler": "claude-dev4-ai-settled",
                     "from": f"{r['labeler']}:{r['id']}"})
    for r in rows:
        if not normalize_speech(r["speech"]):
            raise SystemExit(f"empty speech in {r['doc']} {r['id']}")
    sample = json.loads((WS4 / "sample.json").read_text())
    notes = {(p["doc"], p["page"]): p for p in json.loads((LABELS / "pass1-pages.json").read_text())}
    notes2 = {(p["doc"], p["page"]): p for p in json.loads((LABELS / "pass2-pages.json").read_text())}
    page_rows = [{"doc": s["doc"], "page": s["page"],
                  "labels": sum((r["doc"], r["page"]) == (s["doc"], s["page"]) for r in rows),
                  "more": bool(notes.get((s["doc"], s["page"]), {}).get("more")
                               or notes2.get((s["doc"], s["page"]), {}).get("more")),
                  "note": notes.get((s["doc"], s["page"]), {}).get("note", "")} for s in sample]
    write(FINAL, rows)
    PAGES.write_text(json.dumps(page_rows, indent=0) + "\n")
    digest = hashlib.sha256(FINAL.read_bytes()).hexdigest()
    LOCK.write_text(f"{digest}  bench/dev4.jsonl\n")
    print(f"{len(rows)} settled labels on {sum(p['labels'] > 0 for p in page_rows)} pages; sha256 {digest}")


if __name__ == "__main__":
    command = sys.argv[1]
    {"snap": lambda: snap(sys.argv[2]), "agree": agree, "final": final}[command]()
