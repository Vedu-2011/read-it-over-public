"""Dev-only: check a fixed PDF against its original.

usage: python -m engine.dev.verify_fix original.pdf fixed.pdf [--page 9] [--json out.json]
Checks: pixels identical at 150 dpi on every page (PDFium), same glyphs/text on every page (our reader and
pdfminer), qpdf --check, veraPDF PDF/UA-1 failed rule TYPES (clause-test) new vs the original, and lists the
Formula elements with their Alt text for one page.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from pypdf import PdfReader

from engine.dev.compare_pixels import compare
from engine.glyphs import read_pages


def same_text(a: bytes, b: bytes) -> dict:
    pa, pb = read_pages(a), read_pages(b)
    bad = [x.page for x, y in zip(pa, pb) if x.text() != y.text() or
           [g.bbox for g in x.glyphs] != [g.bbox for g in y.glyphs]]
    out = {"pages": len(pa), "glyphs": sum(len(p.glyphs) for p in pa), "pages_with_text_changes": bad}
    try:
        from pdfminer.high_level import extract_text
        import io
        ta, tb = extract_text(io.BytesIO(a)), extract_text(io.BytesIO(b))
        out["pdfminer_text_equal"] = ta == tb
        out["pdfminer_chars"] = len(ta)
    except ImportError:
        out["pdfminer_text_equal"] = None
    return out


def qpdf_check(path: str) -> dict:
    if not shutil.which("qpdf"):
        return {"ran": False}
    p = subprocess.run(["qpdf", "--check", path], capture_output=True, text=True)
    return {"ran": True, "exit": p.returncode, "last_line": (p.stdout.strip().splitlines() or [""])[-2:]}


def vera_rules(path: str) -> set[str] | None:
    if not shutil.which("verapdf"):
        return None
    p = subprocess.run(["verapdf", "-f", "ua1", "--format", "json", "--maxfailuresdisplayed", "1", path],
                       capture_output=True, text=True)
    data = json.loads(p.stdout)
    out = set()
    for job in data["report"]["jobs"]:
        for result in job["validationResult"]:
            for rule in result["details"]["ruleSummaries"]:
                if rule["status"] == "failed":
                    out.add(f"{rule['clause']}-{rule['testNumber']}: {rule['description'][:90]}")
    return out


def formulas_on_page(path: str, page_number: int) -> list[dict]:
    reader = PdfReader(path)
    page_ref = reader.pages[page_number - 1].indirect_reference
    root = reader.trailer["/Root"].get("/StructTreeRoot")
    found: list[dict] = []

    def walk(node, depth=0):
        obj = node.get_object()
        if not hasattr(obj, "get") or depth > 60:
            return
        pg = obj.raw_get("/Pg") if "/Pg" in obj else None
        if obj.get("/S") == "/Formula" and getattr(pg, "idnum", None) == page_ref.idnum:
            found.append({"alt": str(obj.get("/Alt")), "mcids": [int(k) for k in obj.get("/K", [])
                                                               if isinstance(k, int)]})
        k = obj.get("/K")
        for kid in (k if isinstance(k, list) else [k] if k is not None else []):
            if not isinstance(kid, int):
                walk(kid, depth + 1)

    if root is not None:
        walk(root)
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("original")
    ap.add_argument("fixed")
    ap.add_argument("--page", type=int, default=9)
    ap.add_argument("--json")
    args = ap.parse_args()
    a, b = Path(args.original).read_bytes(), Path(args.fixed).read_bytes()
    pixels = compare(args.original, args.fixed, 150)
    text = same_text(a, b)
    qpdf_a, qpdf_b = qpdf_check(args.original), qpdf_check(args.fixed)
    va, vb = vera_rules(args.original), vera_rules(args.fixed)
    result = {
        "header": [a[:8].decode("latin-1"), b[:8].decode("latin-1")],
        "pixels": pixels,
        "text": text,
        "qpdf_original": qpdf_a, "qpdf_fixed": qpdf_b,
        "verapdf_ua1_failed_rule_types_original": sorted(va) if va is not None else None,
        "verapdf_ua1_failed_rule_types_fixed": sorted(vb) if vb is not None else None,
        "verapdf_new_failure_types": sorted(vb - va) if va is not None else None,
        "verapdf_failure_types_gone": sorted(va - vb) if va is not None else None,
        f"formulas_page_{args.page}": formulas_on_page(args.fixed, args.page),
    }
    passed = (pixels["same"] and not text["pages_with_text_changes"] and text.get("pdfminer_text_equal") is not False
              and qpdf_b.get("exit", 0) == 0 and not result["verapdf_new_failure_types"])
    result["passed"] = bool(passed)
    out = json.dumps(result, indent=2)
    if args.json:
        Path(args.json).write_text(out)
    print(out)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
