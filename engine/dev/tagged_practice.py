"""Dev only (fh4 job 040, step 7): the "practice" number. Of the labelled math pieces on the DEV-3 practice worksheets,
how many does the fixer write into the file (a Formula tag with the words), before this job (origin/next's fixer) and
after it, on the same readings.

    .venv/bin/python -m engine.dev.tagged_practice --next /tmp/next-engine [--out docs/evidence/tagged-practice.json]

A label counts as written when the reading it matches (bench.score.match_readings, the scorer's own pairing) is in
report["formulas_written"]. DEV-3 only: bench.worksheets_report.load_inputs refuses anything frozen or not DEV-3.
Nothing here says what a screen reader does; none was tested.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import pikepdf

from bench.score import match_readings
from bench.worksheets_report import load_inputs
from data.worksheets import DEV3
from engine.dev.tagged_survey import _safe

REPO = Path(__file__).resolve().parents[2]


def _old_report(next_dir: str, pdf_path: str, readings: list[dict]) -> dict:
    code = ("import json,sys;from engine.fix import fix;"
            "_,r=fix(open(sys.argv[1],'rb').read(),json.load(open(sys.argv[2])));json.dump(r,open(sys.argv[3],'w'))")
    with tempfile.TemporaryDirectory(prefix="fh4-040-practice-") as tmp:
        src, dst = os.path.join(tmp, "r.json"), os.path.join(tmp, "out.json")
        Path(src).write_text(json.dumps(readings))
        subprocess.run([sys.executable, "-c", code, pdf_path, src, dst], check=True, cwd=next_dir,
                       env={**os.environ, "PYTHONPATH": next_dir}, stdout=subprocess.DEVNULL)
        return json.loads(Path(dst).read_text())


def _tagged_pages(path: str) -> set[int]:
    with pikepdf.open(path) as pdf:
        return {n for n, p in enumerate(pdf.pages, 1) if "/StructParents" in p.obj}


def main() -> None:
    from engine import read
    from engine.fix import fix
    ap = argparse.ArgumentParser()
    ap.add_argument("--next", required=True)
    ap.add_argument("--out", default=str(REPO / "docs/evidence/tagged-practice.json"))
    args = ap.parse_args()
    labels, pages = load_inputs()
    by_doc = defaultdict(set)
    for p in pages:
        by_doc[p["doc"]].add(p["page"])
    rows = []
    for doc in sorted(by_doc):
        path = str(_safe(DEV3 / f"{doc}.pdf"))
        data = Path(path).read_bytes()
        readings = read(data, doc, sorted(by_doc[doc]))
        _, after = fix(data, readings)
        before = _old_report(args.next, path, readings)
        tagged = _tagged_pages(path)
        doc_labels = [lb for lb in labels if lb["doc"] == doc]
        matched, _ = match_readings(doc_labels, readings)
        skipped = {e["id"]: e.get("tag_why") or e["why"] for e in after["formulas_skipped"]}
        for i, label in enumerate(doc_labels):
            rid = readings[matched[i]]["id"] if i in matched else None
            rows.append({"doc": doc, "page": label["page"], "label": label.get("id"), "tagged_page": label["page"] in tagged,
                         "reading": rid, "before": rid in before["formulas_written"],
                         "after": rid in after["formulas_written"],
                         "left_because": None if rid in after["formulas_written"] else
                         "not_found" if rid is None else skipped.get(rid, "not_written")})
    total = {"labels": len(rows), "on_tagged_pages": sum(r["tagged_page"] for r in rows),
             "written_before": sum(r["before"] for r in rows), "written_after": sum(r["after"] for r in rows),
             "on_tagged_pages_written_before": sum(r["before"] for r in rows if r["tagged_page"]),
             "on_tagged_pages_written_after": sum(r["after"] for r in rows if r["tagged_page"]),
             "lost": sum(r["before"] and not r["after"] for r in rows)}
    by = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        by[r["doc"]][0] += 1
        by[r["doc"]][1] += r["before"]
        by[r["doc"]][2] += r["after"]
    total["left_because"] = dict(Counter(r["left_because"] for r in rows if not r["after"]).most_common())
    total["left_because_on_tagged_pages"] = dict(Counter(r["left_because"] for r in rows
                                                         if not r["after"] and r["tagged_page"]).most_common())
    total["by_doc"] = {d: {"labels": v[0], "before": v[1], "after": v[2]} for d, v in sorted(by.items())}
    Path(args.out).write_text(json.dumps({"total": total, "rows": rows}, indent=1) + "\n")
    print(json.dumps(total, indent=1))


if __name__ == "__main__":
    main()
