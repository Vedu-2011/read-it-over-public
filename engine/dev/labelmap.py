"""Find the engine's glyphs and bars for one publisher label (the label stores its own glyph boxes).

Label glyph "i" values come from data/pdf_tags and are NOT engine indices, so glyphs are matched by character, x centre and
bottom edge. Bars are the page's thin horizontal lines inside the label box. Training/benchmark helper only.
"""
from __future__ import annotations

from engine.rules import Box, PageMath

MATCH_DIST = 1.5   # points between box centres


def label_region(pm: PageMath, label: dict) -> tuple[list[int], list[int], float]:
    """(engine glyph ids, hbar line ids, share of label glyphs found)."""
    by_ch: dict[str, list] = {}
    for g in pm.page.glyphs:
        if g.ch:
            by_ch.setdefault(g.ch, []).append(g)
    found: set[int] = set()
    wanted = [lg for lg in label.get("glyphs", []) if (lg.get("ch") or "").strip()]
    hit = 0
    for lg in wanted:
        x0, y0, x1, y1 = lg["bbox"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        best, best_d = None, MATCH_DIST
        for g in by_ch.get(lg["ch"], []):
            gx0, gy0, gx1, gy1 = g.bbox
            # tops differ between readers (font box vs cap height), so compare x centre and the bottom edge
            d = max(abs((gx0 + gx1) / 2 - cx), min(abs(gy0 - y0), abs((gy0 + gy1) / 2 - cy)))
            if d <= best_d and g.i not in found:
                best, best_d = g.i, d
        if best is not None:
            found.add(best)
            hit += 1
    bx = Box(*label["bbox"])
    if not wanted:                       # box-only labels (the NY Q16 DEV set): every glyph centred inside the box
        found = {g.i for g in pm.page.glyphs if g.ch and g.ch.strip()
                 and bx.x0 - 1 <= pm.box[g.i].cx <= bx.x1 + 1 and bx.y0 - 1 <= pm.box[g.i].cy <= bx.y1 + 1}
        hit = len(found)
        wanted = list(found)
    lines = [k for k, ln in enumerate(pm.page.lines) if ln.kind == "hbar"
             and ln.bbox[0] >= bx.x0 - 1.5 and ln.bbox[2] <= bx.x1 + 1.5
             and bx.y0 - 1.5 <= (ln.bbox[1] + ln.bbox[3]) / 2 <= bx.y1 + 1.5]
    return sorted(found), lines, (hit / len(wanted)) if wanted else 0.0


def roots_in(pm: PageMath, glyph_ids) -> list:
    pool = set(glyph_ids)
    return [r for r in pm.root_seeds() if r[0] in pool]
