"""Ways paint can hide or change a letter that a glance at the text alone misses, found by trying hard to make the
engine say something wrong:

- A small box painted over only part of a letter: two white specks over the upright of a + leave a minus sign.
- A pen line drawn across only part of a letter: a short white stroke over the upright of a + does the same.
- A letter painted in the same colour as the band under it: grey text on a grey band cannot be seen. When the band's
  colour cannot be worked out (a shading, a pattern, a blend), the letter may not show either.

Each one only makes the reader unsure of a letter; none of them changes what is read.
"""
from __future__ import annotations

import math
import numpy as np

from . import ink

Box = tuple[float, float, float, float]

PART_MIN = 0.1        # paint over at least this share of a letter's width and of its height may change its shape
GRID = 7              # sample points across a letter's ink box when the paint is not a plain rectangle
CONTRAST = 0.2        # text this close in lightness (0 black, 1 white) to the band under it cannot be seen
BAND_MIN = 3.0        # a filled area smaller than this (points) is not a band text can sit on
UNKNOWN = -1.0        # the lightness of paint nobody can work out (a shading, a pattern): text on it may not show


def part_hidden(paint: Box, polys, even_odd: bool, letter: Box) -> bool:
    """Does the paint reach over a real share of the letter's ink box (not only its middle)?"""
    x0, y0 = max(paint[0], letter[0]), max(paint[1], letter[1])
    x1, y1 = min(paint[2], letter[2]), min(paint[3], letter[3])
    lw, lh = letter[2] - letter[0], letter[3] - letter[1]
    if lw <= 0 or lh <= 0 or x1 - x0 < PART_MIN * lw or y1 - y0 < PART_MIN * lh:
        return False
    if polys is None or ink.is_plain_rect([list(p) for p in polys]):
        return True
    pts = [(letter[0] + lw * (i + 0.5) / GRID, letter[1] + lh * (j + 0.5) / GRID)
           for i in range(GRID) for j in range(GRID)]
    corners = [p for poly in polys for p in poly]
    return any(ink._inside_polys(p, polys, even_odd) for p in pts) or \
        any(letter[0] < x < letter[2] and letter[1] < y < letter[3] for x, y in corners)


def same_colour(text_lum: dict[int, float], centres: dict[int, tuple[float, float]], fills: list) -> set[int]:
    """Letters whose colour is too close to the last filled area painted under them before them.
    fills: (glyphs drawn before it, box, lightness or None, outline polygons or None, even-odd)."""
    if not text_lum or not fills:
        return set()
    seq = np.array([f[0] for f in fills])
    box = np.array([f[1] for f in fills], dtype=float)
    lum = np.array([f[2] for f in fills], dtype=float)
    out = set()
    for i, t in text_lum.items():
        cx, cy = centres[i]
        hit = np.nonzero((seq <= i) & (box[:, 0] <= cx) & (box[:, 2] >= cx) & (box[:, 1] <= cy) & (box[:, 3] >= cy))[0]
        under = next((lum[k] for k in hit[::-1] if _holds(fills[k], cx, cy)), np.nan)
        if not np.isnan(under) and (under == UNKNOWN or abs(under - t) < CONTRAST):
            out.add(i)
    return out


def _holds(fill, x: float, y: float) -> bool:
    polys, even_odd = fill[3], fill[4]
    return polys is None or ink._inside_polys((x, y), polys, even_odd)


def stroke_hides(a: tuple[float, float], b: tuple[float, float], pen: float, letter: Box) -> bool:
    """Does a pen line from a to b, this wide, run over a real share of the letter's ink box?"""
    lw, lh = letter[2] - letter[0], letter[3] - letter[1]
    need = PART_MIN * min(lw, lh)
    if lw <= 0 or lh <= 0 or pen < need:
        return False
    half = pen / 2
    return _clipped_length(a, b, (letter[0] - half, letter[1] - half, letter[2] + half, letter[3] + half)) >= need


def _clipped_length(a, b, box: Box) -> float:
    """Length of the part of segment a-b inside box (Liang-Barsky)."""
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - box[0]), (dx, box[2] - ax), (-dy, ay - box[1]), (dy, box[3] - ay)):
        if p == 0:
            if q < 0:
                return 0.0
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return 0.0
    return (t1 - t0) * math.sqrt(dx * dx + dy * dy)
