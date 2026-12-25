"""One prompt for every reader: the marks a PDF stores for one piece of math, written as text.

The same function is used for made-up pages (training) and real practice pages (the test).
"""
from __future__ import annotations

from statistics import median

ASK = ("A worksheet PDF stores one piece of math as loose marks. Each line is one mark, in file order: character, left edge, "
       "height of its baseline, width, letter size. A line that starts with BAR is a thin drawn line: left edge, right edge, "
       "height. The usual letter size is 100. Say the math in words, the way a teacher reads it aloud. "
       "Answer with the words only.\n\n")
MAX_MARKS = 60


def prompt(marks: list[tuple], bars: list[tuple]) -> str:
    """marks: (character, left, baseline, width, size) in file order. bars: (left, right, height). Any unit, y up."""
    unit = 100 / median(m[4] for m in marks)
    x0 = min([m[1] for m in marks] + [b[0] for b in bars])
    y0 = min(m[2] for m in marks)
    n = lambda v: str(round(v * unit))
    rows = [" ".join([m[0], n(m[1] - x0), n(m[2] - y0), n(m[3]), n(m[4])]) for m in marks[:MAX_MARKS]]
    rows += [" ".join(["BAR", n(b[0] - x0), n(b[1] - x0), n(b[2] - y0)]) for b in bars[:12]]
    return ASK + "\n".join(rows)


def from_page(page, bbox, margin: float = 1.0) -> str | None:
    """The prompt for a labelled box on a real page. None when no letters are stored there."""
    a, b, c, d = bbox[0] - margin, bbox[1] - margin, bbox[2] + margin, bbox[3] + margin
    marks = []
    for g in page.glyphs:
        x, y = (g.bbox[0] + g.bbox[2]) / 2, (g.bbox[1] + g.bbox[3]) / 2
        if g.visible and a <= x <= c and b <= y <= d and (g.ch is None or g.ch.strip()):
            marks.append((g.ch or "?", g.bbox[0], g.origin[1], g.bbox[2] - g.bbox[0], g.size))
    bars = [(ln.bbox[0], ln.bbox[2], (ln.bbox[1] + ln.bbox[3]) / 2) for ln in page.lines
            if ln.visible and ln.kind == "hbar" and a <= (ln.bbox[0] + ln.bbox[2]) / 2 <= c
            and b <= (ln.bbox[1] + ln.bbox[3]) / 2 <= d]
    return prompt(marks, bars) if marks else None
