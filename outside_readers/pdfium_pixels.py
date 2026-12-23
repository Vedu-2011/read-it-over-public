"""PDFium draws every page of the original and the fixed copy at 150 dpi and counts pixels that differ.

    python outside_readers/pdfium_pixels.py out.json orig1.pdf fixed1.pdf [orig2.pdf fixed2.pdf ...]

For every page that differs it saves before / after / diff pictures beside out.json (folder pixel-diffs/pdfium/).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image

DPI = 150


def render(doc, i) -> np.ndarray:
    return np.asarray(doc[i].render(scale=DPI / 72).to_pil().convert("RGB"), dtype=np.int16)


def compare(a: str, b: str, diffs: Path) -> dict:
    da, db = pdfium.PdfDocument(a), pdfium.PdfDocument(b)
    try:
        if len(da) != len(db):
            return {"error": f"page count {len(da)} vs {len(db)}"}
        different = []
        for i in range(len(da)):
            ia, ib = render(da, i), render(db, i)
            if ia.shape != ib.shape:
                different.append({"page": i + 1, "pixels": -1})
                continue
            mask = np.abs(ia - ib).max(axis=2) > 0
            if mask.any():
                different.append({"page": i + 1, "pixels": int(mask.sum())})
                stem = f"{Path(a).name.split('.')[0]}-p{i + 1}"
                diffs.mkdir(parents=True, exist_ok=True)
                Image.fromarray(ia.astype(np.uint8)).save(diffs / f"{stem}-before.png")
                Image.fromarray(ib.astype(np.uint8)).save(diffs / f"{stem}-after.png")
                Image.fromarray((~mask * 255).astype(np.uint8)).save(diffs / f"{stem}-diff.png")
        return {"pages_checked": len(da), "pages_different": different}
    finally:
        da.close()
        db.close()


def main() -> int:
    out, files = Path(sys.argv[1]), sys.argv[2:]
    diffs = out.parent / "pixel-diffs" / "pdfium"
    result = {"renderer": f"PDFium {pdfium.PDFIUM_INFO}", "dpi": DPI, "pictures": {}}
    for a, b in zip(files[::2], files[1::2]):
        try:
            result["pictures"][Path(a).name] = compare(a, b, diffs)
        except Exception as e:  # one bad file must not stop the others
            result["pictures"][Path(a).name] = {"error": f"{type(e).__name__}: {e}"[:300]}
    out.write_text(json.dumps(result))
    print(f"{result['renderer']}: {len(files) // 2} pairs -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
