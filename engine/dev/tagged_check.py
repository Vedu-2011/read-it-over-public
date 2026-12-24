"""Dev only (fh4 job 040, step 6): fix every practice file and check the result with tools apart from the fixer.

    .venv/bin/python -m engine.dev.tagged_check [--next /tmp/next-engine] [--out docs/evidence/tagged-check.json]

Practice files only (the same list as engine/dev/tagged_survey.py: the DEV-3 worksheets and the Massachusetts
2021-2024 and New York 2023 state tests); any path with "frozen" in it is refused. Each file is read whole, fixed,
then checked:
- tag tree: engine/dev/tag_walk.py (pikepdf) compares the tag tree of origin/next's fix (which leaves pages that
  already have tags as they are) with this branch's fix (text and order, each piece reached once, ParentTree,
  every old tag kept, only Formula tags added); without --next it compares with the original file
- pictures: every page whose content changed (against origin/next's fix) is drawn at 150 dpi before and after and must match pixel for pixel;
  every other page keeps its content stream byte for byte
- twice: the fixed file is read and fixed again; the second fix writes nothing and changes no tag
- untagged: a file with no tags must come out byte-identical to the fixer on origin/next (--next: a folder holding
  origin/next's engine package, made with `git archive origin/next engine | tar -x -C <folder>`)
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pikepdf
import pypdfium2 as pdfium

from engine.dev.tag_walk import compare as compare_tags, walk
from engine.dev.tagged_survey import _safe, practice_jobs

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable


def _render(path: str, pages: list[int]) -> dict[int, np.ndarray]:
    doc = pdfium.PdfDocument(path)
    out = {n: np.asarray(doc[n - 1].render(scale=150 / 72).to_pil().convert("RGB"), dtype=np.int16) for n in pages}
    doc.close()
    return out


def _contents(path: str) -> list[bytes]:
    with pikepdf.open(path) as pdf:
        out = []
        for page in pdf.pages:
            c = page.obj.get("/Contents")
            if c is None:
                out.append(b"")
            elif isinstance(c, pikepdf.Array):
                out.append(b"\n".join(s.read_bytes() for s in c))
            else:
                out.append(c.read_bytes())
        return out


def _is_tagged(path: str) -> bool:
    with pikepdf.open(path) as pdf:
        return "/StructTreeRoot" in pdf.Root or any("/StructParents" in p.obj for p in pdf.pages)


def _old_fix(next_dir: str, pdf_path: str, readings: list[dict], out_path: str) -> None:
    code = ("import json,sys;from engine.fix import fix;"
            "out,_=fix(open(sys.argv[1],'rb').read(),json.load(open(sys.argv[2])));open(sys.argv[3],'wb').write(out)")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(readings, f)
    env = {**os.environ, "PYTHONPATH": next_dir}
    subprocess.run([PY, "-c", code, pdf_path, f.name, out_path], check=True, env=env, cwd=next_dir,
                   stdout=subprocess.DEVNULL)
    os.unlink(f.name)


def check_file(job) -> dict:
    from engine import read
    from engine.fix import fix
    kind, path, _pages, next_dir, work = job
    path = str(_safe(Path(path)))
    stem = Path(path).stem
    data = Path(path).read_bytes()
    readings = read(data, stem)
    out, rep = fix(data, readings)
    fixed = os.path.join(work, f"{stem}.fixed.pdf")
    Path(fixed).write_bytes(out)
    row = {"kind": kind, "doc": stem, "readings": len(readings), "tagged": _is_tagged(path),
           "written": len(rep["formulas_written"]),
           "written_into_tags": sum(p["written"] for p in rep["pages_written_into_tags"]),
           "already_spoken": sum(p["already_spoken"] for p in rep["pages_written_into_tags"]),
           "tag_why": dict(Counter(e.get("tag_why") for e in rep["formulas_skipped"]
                                   if e["why"] == "page_already_tagged").most_common()),
           "problems": []}
    problems = row["problems"]
    base = path
    if next_dir:            # origin/next's fixer on the same readings: what changed is only what this job changed
        base = os.path.join(work, f"{stem}.next.pdf")
        _old_fix(next_dir, path, readings, base)
        row["same_as_next"] = Path(base).read_bytes() == out
        if not row["tagged"] and not row["same_as_next"]:
            problems.append("untagged file differs from origin/next's fix")
    problems += [f"tags: {p}" for p in compare_tags(walk(base), walk(fixed))]
    before, after = _contents(base), _contents(fixed)
    changed = [n for n in range(1, len(before) + 1) if before[n - 1] != after[n - 1]]
    row["pages_changed"] = len(changed)
    expected = {p["page"] for p in rep["pages_tagged"]} | {p["page"] for p in rep["pages_written_into_tags"]
                                                           if p["written"]}
    for n in changed:
        if n not in expected:
            problems.append(f"page {n}: content changed but the report names no write there")
    for k in range(0, len(changed), 8):
        chunk = changed[k:k + 8]
        a, b = _render(path, chunk), _render(fixed, chunk)    # against the original file
        for n in chunk:
            if a[n].shape != b[n].shape or (np.abs(a[n] - b[n]).max(axis=2) > 0).any():
                problems.append(f"page {n}: picture changed at 150 dpi")
    if rep["formulas_written"]:
        again = read(out, stem)
        out2, rep2 = fix(out, again)
        twice = os.path.join(work, f"{stem}.twice.pdf")
        Path(twice).write_bytes(out2)
        row["second_written"] = len(rep2["formulas_written"])
        if rep2["formulas_written"]:
            problems.append(f"second fix wrote {len(rep2['formulas_written'])} more: {rep2['formulas_written'][:5]}")
        problems += [f"twice: {p}" for p in compare_tags(walk(fixed), walk(twice))]
        if _contents(fixed) != _contents(twice):
            problems.append("second fix changed a page's content")
    for f in os.listdir(work):
        if f.startswith(stem + "."):
            os.unlink(os.path.join(work, f))
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--next", default="")
    ap.add_argument("--out", default=str(REPO / "docs/evidence/tagged-check.json"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    work = tempfile.mkdtemp(prefix="fh4-040-check-")
    jobs = [(k, p, pg, args.next, work) for k, p, pg in practice_jobs()
            if args.only is None or Path(p).stem in args.only]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(check_file, jobs))
    total = Counter()
    for r in rows:
        total.update({k: r[k] for k in ("readings", "written", "written_into_tags", "already_spoken")})
        print(f"{r['kind']:5} {r['doc']:18} written {r['written']:4} into tags {r['written_into_tags']:4} "
              f"spoken {r['already_spoken']:4} problems {len(r['problems'])}", flush=True)
        for p in r["problems"][:5]:
            print("      ", p)
    summary = {"files": len(rows), "files_with_problems": sum(bool(r["problems"]) for r in rows), **total,
               "tag_why": dict(sum((Counter(r["tag_why"]) for r in rows), Counter()).most_common()),
               "untagged_same_as_next": [r["doc"] for r in rows if not r["tagged"] and r.get("same_as_next")],
               "untagged_not_same": [r["doc"] for r in rows if not r["tagged"] and r.get("same_as_next") is False],
               "pages_changed": sum(r["pages_changed"] for r in rows),
               "pages_picture_changed": [(r["doc"], p) for r in rows for p in r["problems"] if "picture" in p]}
    print(json.dumps(summary, indent=1))
    Path(args.out).write_text(json.dumps({"summary": summary, "files": rows}, indent=1) + "\n")
    return 0 if not summary["files_with_problems"] else 1


if __name__ == "__main__":
    sys.exit(main())
