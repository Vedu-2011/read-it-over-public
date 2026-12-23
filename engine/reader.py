"""engine.read(): every math expression on every page, as Reading dicts (docs/CONTRACTS.md)."""
from __future__ import annotations

from .check import check
from .glyphs import read_pages
from .mathml import to_mathml
from .rules import PageMath, find_expressions

MODES = ("rules", "model")

# Rules mode has no trained model, so there is no measured confidence yet. These two fixed values only say
# "passed every self-check" or "did not"; they are NOT calibrated probabilities (the model in job 020 adds those).
CONFIDENCE_CHECKED = 0.9
CONFIDENCE_FAILED = 0.2
ENGINE_MODE = "rules"


def read(pdf_bytes: bytes, doc: str = "", pages: list[int] | None = None,
         fraction_style: str = "teacher", mode: str = ENGINE_MODE) -> list[dict]:
    """fraction_style: "teacher" ("four fourths", the default) or "over" (Massachusetts wording, "four over four").
    mode: "rules" (default) or "model": the rules still find where the math is; the trained relation model
    (engine/relations.py) builds the tree, and its calibrated confidence must reach the model's cant_tell_cut."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    readings: list[dict] = []
    for page in read_pages(pdf_bytes, pages):
        parser = None
        if mode == "model":
            from .relations import ModelParser
            parser = ModelParser(PageMath(page))
        for expr in find_expressions(page):
            tree, confidence = expr.tree, None
            if parser is not None:
                got = parser.parse(expr.glyphs, expr.lines)
                tree, confidence = got.tree, got.confidence
            result = check(page, expr.glyphs, expr.lines, tree, expr.bbox, fraction_style)
            if confidence is not None:
                if result.status != "ok":   # the checker found a problem: the model's own score no longer counts
                    confidence = min(confidence, CONFIDENCE_FAILED)
                result = _apply_cut(result, confidence, parser.model.cant_tell_cut)
            try:
                mathml = to_mathml(tree)
            except ValueError:
                mathml = None
            readings.append({
                "doc": doc,
                "page": page.page,
                "id": expr.id,
                "bbox": expr.bbox.as_list(),
                "glyphs": [page.glyphs[i].to_contract() for i in expr.glyphs],
                "tree": tree,
                "speech": result.speech,
                "mathml": mathml,
                "status": result.status,
                "why": result.why,
                "confidence": (round(confidence, 4) if confidence is not None
                               else CONFIDENCE_CHECKED if result.status == "ok" else CONFIDENCE_FAILED),
                # extensions (fh1 may add fields, never rename): what the checker saw, and which engine read it
                "problems": result.problems,
                "mode": mode,
            })
    return readings


def _apply_cut(result, confidence: float, cut: float | None):
    """A tree that passed every self-check is still "Can't tell" when the model is less sure than the DEV cut."""
    if result.status != "ok" or cut is None or confidence >= cut:
        return result
    return type(result)("cant_tell", "low_confidence",
                        [f"low_confidence: the model is {confidence:.2f} sure, below the cut {cut:.2f}"], result.speech)
