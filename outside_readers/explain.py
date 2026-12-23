"""Why a tag reader said "no": our fixed file, the file's own drawing order, or the check itself.

The fix only wraps the page's drawing commands in marks; it never moves them (analyse.drawing_same checks this).
So the order the marks appear in the content stream is the ORIGINAL file's drawing order, and PDFium's mark ids
come out in that order. For a "no" on one side of a formula we compare the tag order with that drawing order:

  fix moved it     the words read next to the formula are drawn on the other side of it in the original file,
                   so the fix's tag order changed the order (our file is at fault; the engine should fix this);
  drawn that way   tag order and drawing order agree; the original file itself draws those words there
                   (question number drawn last, the next column, a chart label). Our file kept the source's order;
  drawn on top     the next words are drawn over the formula's own box (a check mark over "="): no before/after;
  thin box         the reader gave the neighbour a box under 2 points tall, so the page-position test is not
                   meaningful (reader's box, not the file).
Words not found / found the wrong number of times are kept as they are (none were seen in the practice run).
"""
from __future__ import annotations

import re

from .analyse import is_formula, pair, squash

FIX_MOVED, DRAWN, ON_TOP, THIN = ("fix moved it", "drawn that way in the original", "drawn on top of the formula",
                                  "reader's box too thin")
CAUSES = (FIX_MOVED, DRAWN, ON_TOP, THIN)
WHY = re.compile(r"the words read (before|after) it .*\(boxes \[([^\]]*)\] vs \[([^\]]*)\]\)")
THIN_PT = 2.0


def drawing_units(pf_page: dict) -> list[dict]:
    """PDFium tag order with each unit's first and last place in the drawing order (its marks' positions)."""
    order = {m: k for k, m in enumerate(dict.fromkeys([*pf_page.get("mcid_text", {}), *pf_page.get("mcid_boxes", {})]))}
    out = []
    for u in pf_page.get("seq", []):
        ms = [str(m) for m in (u.get("mcids", []) if u["kind"] == "alt" else [u.get("mcid")])]
        pos = [order[m] for m in ms if m in order]
        out.append({"kind": u["kind"], "alt": u.get("alt"), "role": u.get("role"),
                    "text": u.get("inner", "") if u["kind"] == "alt" else u.get("text", ""),
                    "pos": min(pos) if pos else None, "last": max(pos) if pos else None})
    return out


def locate(units: list[dict], readings: list[dict]) -> dict[str, int]:
    """reading id -> index of its Formula unit (same pairing as analyse.check_tags)."""
    out, by_words = {}, {}
    for r in readings:
        by_words.setdefault(r["speech"], []).append(r)
    for words, group in by_words.items():
        idx = [i for i, u in enumerate(units) if is_formula(u, words)]
        if len(idx) == len(group):
            out.update({r["id"]: i for r, i in pair(group, units, idx)})
    return out


def next_text(units: list[dict], i: int, step: int) -> dict | None:
    j = i + step
    while 0 <= j < len(units):
        if squash(units[j]["text"]) and units[j]["pos"] is not None:
            return units[j]
        j += step
    return None


def boxes_from(why: str) -> tuple[str, list[float], list[float]] | None:
    m = WHY.search(why)
    if not m:
        return None
    nums = lambda s: [float(v) for v in s.split(",") if v.strip()]
    return m.group(1), nums(m.group(2)), nums(m.group(3))


def on_top(nb: list[float], me: list[float]) -> bool:
    """The neighbour's box sits inside the formula's left-right span and touches its height."""
    if len(nb) != 4 or len(me) != 4:
        return False
    inside_x = nb[0] >= me[0] - 1 and nb[2] <= me[2] + 1
    touches_y = min(nb[3], me[3]) - max(nb[1], me[1]) > -1
    return inside_x and touches_y


def cause(why: str, units: list[dict], i: int | None) -> str | None:
    """Cause of one place failure, or None if it is not a place failure we can read."""
    parsed = boxes_from(why)
    if not parsed or i is None or units[i]["pos"] is None:
        return None
    side, nb, me = parsed
    if len(nb) == 4 and nb[3] - nb[1] < THIN_PT:
        return THIN
    other = next_text(units, i, -1 if side == "before" else 1)
    if other is None:
        return None
    me_first, me_last = units[i]["pos"], units[i]["last"]
    drawn_before, drawn_after = other["pos"] < me_first, other["pos"] > me_last
    if (side == "before" and drawn_after) or (side == "after" and drawn_before):
        return FIX_MOVED
    # drawn on the same side as the tags say, or among the formula's own marks
    return ON_TOP if on_top(nb, me) else DRAWN


def explain(pdfium: dict | None, fixed: str, by_page: dict[int, list[dict]],
            verdicts: dict[str, dict[str, tuple[str, str]]]) -> dict[str, dict[str, str]]:
    """reader -> {reading id: cause} for every place "no" of the tag readers."""
    entry = (pdfium or {}).get("files", {}).get(fixed)
    if not entry or entry.get("error"):
        return {}
    page_of = {r["id"]: p for p, group in by_page.items() for r in group}
    cache: dict[int, tuple[list[dict], dict[str, int]]] = {}
    out: dict[str, dict[str, str]] = {}
    for reader, v in verdicts.items():
        for rid, (verdict, why) in v.items():
            if verdict != "no" or not why.startswith("place:"):
                continue
            p = page_of[rid]
            if p not in cache:
                units = drawing_units(entry["pages"][p - 1])
                cache[p] = (units, locate(units, by_page[p]))
            units, where = cache[p]
            out.setdefault(reader, {})[rid] = cause(why, units, where.get(rid)) or "not sorted"
    return out
