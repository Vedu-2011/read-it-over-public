"""Does ink really show? Helpers for the glyph reader (job 040, reviewer round 2).

A glyph the file draws may still be invisible or hard to see on the page: painted in a palette colour that is white,
painted almost white, put in a layer that is off, cut by a clip that is not a plain rectangle, cut by the page's crop
box, or hidden under a note (annotation). The reader marks such glyphs "unsure" so no reading that uses them is ok.
Pure Python, so it runs in the browser through Pyodide.
"""
from __future__ import annotations

from pypdf.generic import ArrayObject, DictionaryObject

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PALE = 0.9           # paint this light (0 black, 1 white) is very hard to see on white paper
THIN_ALPHA = 0.25    # paint this see-through is very hard to see
CORE = 0.25          # the middle of a glyph box: this share is trimmed off each side before testing a clip
MAX_CLIP_POINTS = 2000   # a clip outline with more corners than this is not tested point by point
_COMPONENTS = {"DeviceGray": 1, "DeviceRGB": 3, "DeviceCMYK": 4}


# ------------------------------------------------------------------ colour

def lightness(kind: str, vals: list[float]) -> float | None:
    """How light a colour is, 0 black to 1 white; None when unknown."""
    if kind == "DeviceGray" and len(vals) == 1:
        return vals[0]
    if kind == "DeviceRGB" and len(vals) == 3:
        r, g, b = vals
        return 0.299 * r + 0.587 * g + 0.114 * b
    if kind == "DeviceCMYK" and len(vals) == 4:
        c, m, y, k = vals
        return lightness("DeviceRGB", [(1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k)])
    if kind in ("Separation", "DeviceN") and vals:
        return 1.0 - max(vals)            # tint 0 is no ink
    return None


def is_white(kind: str, vals: list[float]) -> bool:
    if kind == "DeviceGray" and len(vals) == 1:
        return vals[0] >= 0.999
    if kind == "DeviceRGB" and len(vals) == 3:
        return min(vals) >= 0.999
    if kind == "DeviceCMYK" and len(vals) == 4:
        return max(vals) <= 0.001
    if kind in ("Separation", "DeviceN"):
        return bool(vals) and max(vals) <= 0.001
    return False


def _base_kind(base) -> str:
    base = base.get_object() if hasattr(base, "get_object") else base
    name = str(base[0] if isinstance(base, ArrayObject) else base).lstrip("/")
    if name == "ICCBased" and isinstance(base, ArrayObject):
        return {1: "DeviceGray", 3: "DeviceRGB", 4: "DeviceCMYK"}.get(int(base[1].get_object().get("/N", 0)), "Other")
    return {"G": "DeviceGray", "RGB": "DeviceRGB", "CMYK": "DeviceCMYK", "CalGray": "DeviceGray",
            "CalRGB": "DeviceRGB"}.get(name, name)


def palette_colour(cs_def, index: float) -> tuple[str, list[float]] | None:
    """The colour an Indexed colour space gives for one index: (base kind, values 0..1), or None if unknown."""
    try:
        base, hival, lookup = cs_def[1], int(cs_def[2]), cs_def[3].get_object()
        kind = _base_kind(base)
        n = _COMPONENTS.get(kind)
        if n is None:
            return None
        data = lookup.get_data() if hasattr(lookup, "get_data") else \
            bytes(getattr(lookup, "original_bytes", None) or str(lookup).encode("latin-1"))
        i = max(0, min(int(index), hival))
        entry = data[i * n:(i + 1) * n]
        return (kind, [v / 255 for v in entry]) if len(entry) == n else None
    except (IndexError, KeyError, TypeError, ValueError, AttributeError):
        return None


def colour_def(name, resources):
    """The colour space array a name stands for in the resources, or None."""
    spaces = resources.get("/ColorSpace") if resources is not None else None
    cs = spaces.get_object().get(name) if spaces is not None else None
    cs = cs.get_object() if cs is not None else None
    return cs if isinstance(cs, ArrayObject) else None


# ------------------------------------------------------------------ optional content (layers)

def layer_state(props, root) -> str | None:
    """'off' when the layer is hidden by default, 'unsure' when the reader cannot tell, else None."""
    props = props.get_object() if props is not None and hasattr(props, "get_object") else props
    if not isinstance(props, DictionaryObject):
        return "unsure"
    kind = props.get("/Type")
    if kind == "/OCMD":
        return "unsure"                   # a rule over several layers: not worked out, so not trusted
    if kind != "/OCG":
        return None
    try:
        config = root["/OCProperties"].get_object()["/D"].get_object()
    except (KeyError, TypeError, AttributeError):
        return None
    ref = getattr(props, "indirect_reference", None)

    def listed(key: str) -> bool:
        items = config.get(key)
        items = items.get_object() if items is not None else []
        return any(item.get_object() is props or (ref is not None and getattr(item, "idnum", None) == ref.idnum)
                   for item in items)
    base_off = config.get("/BaseState") == "/OFF"
    return "off" if listed("/OFF") or (base_off and not listed("/ON")) else None


def document_root(doc):
    for attr in ("root_object", "_root_object"):
        root = getattr(doc, attr, None)
        if root is not None:
            return root.get_object()
    try:
        return doc.trailer["/Root"].get_object()
    except (KeyError, AttributeError, TypeError):
        return None


# ------------------------------------------------------------------ clip outlines

def is_plain_rect(polys: list[list[Point]]) -> bool:
    """One axis-aligned rectangle: the clip's outer box already says everything about it."""
    if len(polys) != 1:
        return False
    pts = polys[0][:-1] if len(polys[0]) == 5 and polys[0][0] == polys[0][-1] else polys[0]
    if len(pts) != 4:
        return False
    xs, ys = {round(p[0], 3) for p in pts}, {round(p[1], 3) for p in pts}
    return len(xs) <= 2 and len(ys) <= 2


def _inside_polys(p: Point, polys, even_odd: bool) -> bool:
    x, y = p
    winding = crossings = 0
    for poly in polys:
        n = len(poly)
        for k in range(n):
            (x0, y0), (x1, y1) = poly[k], poly[(k + 1) % n]
            if (y0 <= y) != (y1 <= y):
                xc = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                if xc > x:
                    crossings += 1
                    winding += 1 if y1 > y0 else -1
    return crossings % 2 == 1 if even_odd else winding != 0


def core_points(box: Box) -> list[Point]:
    x0, y0, x1, y1 = box
    dx, dy = (x1 - x0) * CORE, (y1 - y0) * CORE
    a, b, c, d = x0 + dx, y0 + dy, x1 - dx, y1 - dy
    return [(a, b), (c, b), (a, d), (c, d), ((a + c) / 2, (b + d) / 2)]


def clip_test(box: Box, clip: Box | None, outlines) -> str:
    """'in' when the middle of the box is wholly inside every clip, else 'unsure' (part or all of it is cut)."""
    pts = core_points(box)
    if clip is not None:
        cx0, cy0, cx1, cy1 = clip
        if not all(cx0 <= x <= cx1 and cy0 <= y <= cy1 for x, y in pts):
            return "unsure"
    for polys, even_odd in outlines:
        if polys is None:
            return "unsure"               # too many corners to test
        if not all(_inside_polys(p, polys, even_odd) for p in pts):
            return "unsure"
    return "in"


def outline(polys: list[list[Point]], even_odd: bool):
    """A clip outline as kept in the graphics state; None in place of the corners when there are too many."""
    if sum(len(p) for p in polys) > MAX_CLIP_POINTS:
        return (None, even_odd)
    return (tuple(tuple(p) for p in polys), even_odd)


# ------------------------------------------------------------------ strokes and notes

def near_segment(p: Point, a: Point, b: Point, reach: float) -> bool:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2 <= reach * reach


def note_boxes(page) -> list[Box]:
    """Boxes of the notes (annotations) a viewer draws on top of the page: those with a picture and not hidden."""
    out = []
    annots = page.get("/Annots")
    try:
        annots = annots.get_object() if annots is not None else []
        for ref in annots:
            a = ref.get_object()
            flags = int(a.get("/F", 0))
            ap = a.get("/AP")
            if flags & 2 or flags & 32 or ap is None or "/N" not in ap.get_object():
                continue                  # hidden, not shown on screen, or nothing to draw
            x0, y0, x1, y1 = (float(v) for v in a["/Rect"])
            out.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    except (KeyError, TypeError, ValueError, AttributeError):
        return out
    return out

