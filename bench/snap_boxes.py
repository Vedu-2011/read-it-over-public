"""Tighten hand-drawn label boxes to the printed glyphs inside them (data/LABELS.md, DEV-3 and FROZEN C).

Uses glyph POSITIONS only: never the text, never tags, never the engine. A label box becomes the union of
the glyph boxes whose centres fall inside the drawn box (plus a small margin), together with thin drawn rules
(fraction bars, root overlines) that lie wholly inside it. If no glyph centre is inside, the drawn box stays.
Boxes are PDF points, origin bottom-left.

Usage: python3 -m bench.snap_boxes <in.jsonl> <out.jsonl> <pdf folder>
"""
import json
import sys
from pathlib import Path

import pymupdf

MARGIN = 2.0  # points of slack around the drawn box, because boxes are drawn by eye from a 25-pt grid
RULE_HEIGHT = 2.0  # a drawn shape at most this tall counts as a rule (fraction bar, overline)


def glyph_boxes(page) -> list[tuple[float, float, float, float]]:
    """Glyph boxes in PDF points with a bottom-left origin. Positions only; characters are not kept."""
    h = page.rect.height
    out = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for ch in span["chars"]:
                    x0, top, x1, bottom = ch["bbox"]
                    if x1 - x0 <= 0 or bottom - top <= 0 or ch["c"].isspace():
                        continue
                    out.append((x0, h - bottom, x1, h - top))
    return out


def rule_boxes(page) -> list[tuple[float, float, float, float]]:
    """Thin drawn shapes (fraction bars, root overlines) in PDF points, bottom-left origin."""
    h = page.rect.height
    out = []
    for drawing in page.get_drawings():
        r = drawing["rect"]
        if r.width > 0 and r.height <= RULE_HEIGHT:
            out.append((r.x0, h - r.y1, r.x1, h - r.y0))
    return out


def snap(bbox: list[float], glyphs: list[tuple[float, float, float, float]],
         rules: list[tuple[float, float, float, float]] = ()) -> list[float]:
    x0, y0, x1, y1 = bbox
    inside = [g for g in glyphs
              if x0 - MARGIN <= (g[0] + g[2]) / 2 <= x1 + MARGIN and y0 - MARGIN <= (g[1] + g[3]) / 2 <= y1 + MARGIN]
    if not inside:
        return list(bbox)
    inside += [r for r in rules
               if r[0] >= x0 - MARGIN and r[2] <= x1 + MARGIN and r[1] >= y0 - MARGIN and r[3] <= y1 + MARGIN]
    return [round(min(g[0] for g in inside), 1), round(min(g[1] for g in inside), 1),
            round(max(g[2] for g in inside), 1), round(max(g[3] for g in inside), 1)]


def main(src: str, dst: str, folder: str) -> None:
    labels = [json.loads(line) for line in Path(src).read_text().splitlines() if line.strip()]
    cache: dict[tuple[str, int], list] = {}
    moved = 0
    for label in labels:
        key = (label["doc"], int(label["page"]))
        if key not in cache:
            with pymupdf.open(Path(folder) / f"{label['doc']}.pdf") as pdf:
                page = pdf[key[1] - 1]
                cache[key] = (glyph_boxes(page), rule_boxes(page))
        drawn = label.get("bbox_drawn", label["bbox"])
        label["bbox_drawn"] = drawn
        label["bbox"] = snap(drawn, *cache[key])
        moved += label["bbox"] != drawn
    Path(dst).write_text("".join(json.dumps(label) + "\n" for label in labels))
    print(f"{len(labels)} labels, {moved} boxes snapped to glyphs, {len(labels) - moved} kept as drawn")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
