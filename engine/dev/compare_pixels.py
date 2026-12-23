"""Dev-only check: render two PDFs at the same dpi and compare every page pixel by pixel.

Uses pypdfium2 (Chrome's PDF renderer, PDFium). Not used by the engine at run time.
usage: python -m engine.dev.compare_pixels a.pdf b.pdf [--dpi 150]
"""
import argparse
import json
import sys

import numpy as np
import pypdfium2 as pdfium


def compare(path_a: str, path_b: str, dpi: int = 150) -> dict:
    doc_a, doc_b = pdfium.PdfDocument(path_a), pdfium.PdfDocument(path_b)
    if len(doc_a) != len(doc_b):
        return {"same": False, "why": f"page count {len(doc_a)} vs {len(doc_b)}"}
    scale = dpi / 72
    pages = []
    for i in range(len(doc_a)):
        img_a = np.asarray(doc_a[i].render(scale=scale).to_pil().convert("RGB"), dtype=np.int16)
        img_b = np.asarray(doc_b[i].render(scale=scale).to_pil().convert("RGB"), dtype=np.int16)
        if img_a.shape != img_b.shape:
            pages.append({"page": i + 1, "diff_pixels": -1, "why": "size differs"})
            continue
        diff = np.abs(img_a - img_b).max(axis=2)
        pages.append({"page": i + 1, "diff_pixels": int((diff > 0).sum()), "max_diff": int(diff.max())})
    return {
        "same": all(p["diff_pixels"] == 0 for p in pages),
        "dpi": dpi,
        "renderer": f"pypdfium2 {pdfium.PYPDFIUM_INFO} / PDFium {pdfium.PDFIUM_INFO}",
        "pages_checked": len(pages),
        "pages_different": [p for p in pages if p["diff_pixels"] != 0],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--dpi", type=int, default=150)
    args = ap.parse_args()
    result = compare(args.a, args.b, args.dpi)
    print(json.dumps(result, indent=2))
    return 0 if result["same"] else 1


if __name__ == "__main__":
    sys.exit(main())
