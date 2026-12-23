"""engine.read(): every math expression on every page, as Reading dicts (docs/CONTRACTS.md)."""
from __future__ import annotations

from .check import CheckResult, check
from .glyphs import read_pages
from .mathml import to_mathml
from .rules import STOPPED, PageMath, stopped_on
from .finder import FINDERS, find_math
from .tree import lines_row

MODES = ("rules", "model")

# Rules mode has no trained model, so there is no measured confidence yet. These two fixed values only say
# "passed every self-check" or "did not"; they are NOT calibrated probabilities (the model in job 020 adds those).
CONFIDENCE_CHECKED = 0.9
CONFIDENCE_FAILED = 0.2
ENGINE_MODE = "rules"
DEFAULT_FINDER = "both"


def read(pdf_bytes: bytes, doc: str = "", pages: list[int] | None = None,
         fraction_style: str = "teacher", mode: str = ENGINE_MODE,
         finder: str = DEFAULT_FINDER) -> list[dict]:
    """fraction_style: "teacher" ("four fourths", the default) or "over" (Massachusetts wording, "four over four").
    finder: where the math is. "both" (default) = position rules plus the trained finder (engine/finder.py),
    "rules" or "trained" alone.
    mode: who builds the tree. "rules" (default) or "model": the trained relation model
    (engine/relations.py) builds the tree, and its calibrated confidence must reach the model's cant_tell_cut."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if finder not in FINDERS:
        raise ValueError(f"finder must be one of {FINDERS}")
    readings: list[dict] = []
    for page in read_pages(pdf_bytes, pages):
        parser = None
        if mode == "model":
            from .relations import ModelParser
            parser = ModelParser(PageMath(page))
        for expr in find_math(page, finder):
            tree, confidence = expr.tree, None
            if parser is not None and not expr.stopped:
                try:
                    got = [parser.parse(gl, ln) for gl, ln in expr.parts]
                    tree, confidence = lines_row([p.tree for p in got]), min(p.confidence for p in got)
                except Exception as err:  # noqa: BLE001 (the same rule as in _checked: this formula is "Can't tell", the file goes on)
                    expr.stopped = stopped_on(err)
            result = _checked(page, expr, tree, fraction_style)
            if confidence is not None:
                if result.status != "ok":   # the checker found a problem: the model's own score no longer counts
                    confidence = min(confidence, CONFIDENCE_FAILED)
                result = _apply_cut(result, confidence, parser.model.cant_tell_cut)
            if page.broken and result.status == "ok":
                result = type(result)("cant_tell", "page_commands_broken",
                                      [f"page_commands_broken: {page.broken} drawing command(s) on this page are "
                                       "malformed, so where things sit cannot be trusted"], result.speech)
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
                "finder": finder,
            })
    return readings


def _checked(page, expr, tree: dict, fraction_style: str) -> CheckResult:
    """An error on one odd formula makes that formula "Can't tell"; the rest of the file is still read."""
    stopped = expr.stopped
    if not stopped:
        try:
            return check(page, expr.glyphs, expr.lines, tree, expr.bbox, fraction_style)
        except Exception as err:  # noqa: BLE001 (engine/dev/fuzz.py still lists every one of these as a crash)
            stopped = stopped_on(err)
    return CheckResult("cant_tell", "low_confidence", [f"low_confidence: {STOPPED} ({stopped})"], None)


def _apply_cut(result, confidence: float, cut: float | None):
    """A tree that passed every self-check is still "Can't tell" when the model is less sure than the DEV cut."""
    if result.status != "ok" or cut is None or confidence >= cut:
        return result
    return type(result)("cant_tell", "low_confidence",
                        [f"low_confidence: the model is {confidence:.2f} sure, below the cut {cut:.2f}"], result.speech)
