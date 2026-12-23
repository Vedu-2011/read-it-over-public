"""engine.read(): every math expression on every page, as Reading dicts (docs/CONTRACTS.md)."""
from __future__ import annotations

from .check import check
from .glyphs import read_pages
from .mathml import to_mathml
from .rules import find_expressions

# Rules mode has no trained model, so there is no measured confidence yet. These two fixed values only say
# "passed every self-check" or "did not"; they are NOT calibrated probabilities (the model in job 020 adds those).
CONFIDENCE_CHECKED = 0.9
CONFIDENCE_FAILED = 0.2
ENGINE_MODE = "rules"


def read(pdf_bytes: bytes, doc: str = "", pages: list[int] | None = None,
         fraction_style: str = "teacher") -> list[dict]:
    """fraction_style: "teacher" ("four fourths", the default) or "over" (Massachusetts wording, "four over four")."""
    readings: list[dict] = []
    for page in read_pages(pdf_bytes, pages):
        for expr in find_expressions(page):
            result = check(page, expr.glyphs, expr.lines, expr.tree, expr.bbox, fraction_style)
            try:
                mathml = to_mathml(expr.tree)
            except ValueError:
                mathml = None
            readings.append({
                "doc": doc,
                "page": page.page,
                "id": expr.id,
                "bbox": expr.bbox.as_list(),
                "glyphs": [page.glyphs[i].to_contract() for i in expr.glyphs],
                "tree": expr.tree,
                "speech": result.speech,
                "mathml": mathml,
                "status": result.status,
                "why": result.why,
                "confidence": CONFIDENCE_CHECKED if result.status == "ok" else CONFIDENCE_FAILED,
                # extensions (fh1 may add fields, never rename): what the checker saw, and which engine read it
                "problems": result.problems,
                "mode": ENGINE_MODE,
            })
    return readings
