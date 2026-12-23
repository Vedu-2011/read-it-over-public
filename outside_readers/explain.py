"""Why a tag reader said "no": our fixed file, the file's own drawing order, or the check itself.

The fix only wraps the page's drawing commands in marks, at most cutting a text array into pieces at a formula's
edge; it never moves, adds or drops a glyph (analyse.drawing_check checks every page).
So the order the marks appear in the content stream is the ORIGINAL file's drawing order, and PDFium's mark ids
come out in that order. For a "no" on one side of a formula we compare the tag order with that drawing order:

  fix moved it     the words read next to the formula are drawn on the other side of it in the original file,
                   so the fix's tag order changed the order (our file is at fault; the engine should fix this);
  drawn that way   tag order and drawing order agree; the original file itself draws those words there
                   (question number drawn last, the next column, a chart label). Our file kept the source's order;
  drawn on top     the next words are drawn over the formula's own box (a check mark over "="): no before/after;
  thin box         the reader gave the neighbour a box under 2 points tall, so the page-position test is not
                   meaningful (reader's box, not the file);
  publisher's order kept
                   the page was already tagged by the publisher, and the fixed file's tag tree reads the same words in
                   the same order as the original's (pdf.js, each Formula counted by the words it holds). The
                   reference on such a page is the publisher's tag order, not the drawing order or the page position,
                   so the before/after-on-the-page test cannot judge it (the check's limit, not our file).
Words not found / found the wrong number of times are kept as they are (none were seen in the practice run).
"""
from __future__ import annotations

import re
import unicodedata

from .analyse import is_formula, pair, squash

FIX_MOVED, DRAWN, ON_TOP, THIN, KEPT = ("fix moved it", "drawn that way in the original", "drawn on top of the formula",
                                        "reader's box too thin", "publisher's tag order kept")
CAUSES = (FIX_MOVED, DRAWN, ON_TOP, THIN, KEPT)
WHY = re.compile(r"the words read (before|after) it .*\(boxes \[([^\]]*)\] vs \[([^\]]*)\]\)")
THIN_PT = 2.0


def letters(s: str | None) -> str:
    """Letters only: NFKC (math italic x -> x) and no spaces."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def tag_words(seq: list[dict]) -> str:
    """The words a page's tag tree holds, in tag order; an element with Alt counts by the words under it."""
    return letters("".join((u.get("inner") if u["kind"] == "alt" else u.get("text")) or "" for u in seq))


def publisher_order(pdfjs: dict | None, orig: str, fixed: str) -> dict:
    """Pages the original already had tags on and the fix put a Formula on: does the fixed tag tree hold the same
    words in the same order (pdf.js)? Also every Formula holding more letters than the engine read (other words
    swallowed into the formula, so its Alt would hide them)."""
    files = (pdfjs or {}).get("files", {})
    a, b = files.get(orig), files.get(fixed)
    if not a or not b or a.get("error") or b.get("error"):
        return {"error": "could not open"}
    before = {p["page"]: p for p in a["pages"]}
    same, differ = [], []
    for p in b["pages"]:
        o = before.get(p["page"])
        if not o or not o.get("tagged") or not any(u.get("role") == "Formula" for u in p.get("seq", [])):
            continue
        (same if tag_words(o["seq"]) == tag_words(p["seq"]) else differ).append(p["page"])
    return {"same": same, "differ": differ}


def extra_words(pdfjs: dict | None, fixed: str, readings: list[dict], slack: int = 2) -> list[str]:
    """Formulas whose own marked text is longer than the glyphs the engine read for that speech on that page."""
    entry = (pdfjs or {}).get("files", {}).get(fixed)
    if not entry or entry.get("error"):
        return []
    read: dict[tuple[int, str], int] = {}
    for r in readings:
        key = (r["page"], letters(r["speech"]))
        read[key] = max(read.get(key, 0), len(letters(r.get("glyph_text"))))
    out = []
    for p in entry["pages"]:
        for u in p.get("seq", []):
            if u.get("role") != "Formula":
                continue
            want = read.get((p["page"], letters(u.get("alt"))))
            inner = letters(u.get("inner"))
            if want is not None and len(inner) > want + slack:
                out.append(f"p{p['page']}: Formula \"{u.get('alt')}\" holds {u.get('inner')!r}")
    return out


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
            verdicts: dict[str, dict[str, tuple[str, str]]], kept_pages: set[int] = frozenset()) -> dict[str, dict[str, str]]:
    """reader -> {reading id: cause} for every place "no" of the tag readers. kept_pages: pages the publisher had
    already tagged whose word order the fix kept (publisher_order "same")."""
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
            if p in kept_pages:
                out.setdefault(reader, {})[rid] = KEPT
                continue
            if p not in cache:
                units = drawing_units(entry["pages"][p - 1])
                cache[p] = (units, locate(units, by_page[p]))
            units, where = cache[p]
            out.setdefault(reader, {})[rid] = cause(why, units, where.get(rid)) or "not sorted"
    return out
