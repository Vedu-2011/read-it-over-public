"""Does a fixed file look the same as the original in a second renderer (poppler)? Writes docs/evidence/poppler-check.json.

    .venv/bin/python -m engine.dev.poppler_check ny2023g3 ny2023g8     # needs pdftoppm
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..fix import fix
from ..reader import read
from data.fetch import ROOT as DATA, source_path
from .finder_table import EVIDENCE

DPI = 60


def pictures(pdf: bytes, folder: Path) -> list[str]:
    folder.mkdir()
    source = folder / "in.pdf"
    source.write_bytes(pdf)
    subprocess.run(["pdftoppm", "-r", str(DPI), str(source), str(folder / "p")], check=True, capture_output=True)
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.glob("p*.ppm"))]


def compare(name: str) -> dict:
    original = source_path(DATA, name).read_bytes()
    readings = read(original)
    fixed, _report = fix(original, readings)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool:
        before, after = pool.map(pictures, (original, fixed), (Path(tmp) / "before", Path(tmp) / "after"))
    assert before and len(before) == len(after), f"{name}: page counts differ"
    return {"doc": name, "pages": len(before), "different": sum(a != b for a, b in zip(before, after)),
            "readings": dict(Counter(r["status"] for r in readings)),
            "original_sha256": hashlib.sha256(original).hexdigest(), "fixed_sha256": hashlib.sha256(fixed).hexdigest()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("docs", nargs="+")
    a = ap.parse_args()
    version = subprocess.run(["pdftoppm", "-v"], capture_output=True, text=True).stderr.splitlines()[0]
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(compare, a.docs))
    result = {"renderer": version, "dpi": DPI, "pages": sum(r["pages"] for r in rows),
              "different": sum(r["different"] for r in rows), "docs": rows}
    (EVIDENCE / "poppler-check.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
