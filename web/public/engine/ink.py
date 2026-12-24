"""Does ink really show? Helpers for the glyph reader (job 040, reviewer round 2).

A glyph the file draws may still be invisible or hard to see on the page: painted in a palette colour that is white,
painted almost white, put in a layer that is off, cut by a clip that is not a plain rectangle, cut by the page's crop
box, or hidden under a note (annotation). The reader marks such glyphs "unsure" so no reading that uses them is ok.
Pure Python, so it runs in the browser through Pyodide.
"""
from __future__ import annotations

import math
import re

from pypdf.generic import ArrayObject, DictionaryObject

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PALE = 0.9           # paint this light (0 black, 1 white) is very hard to see on white paper
THIN_ALPHA = 0.25    # paint this see-through is very hard to see
CORE = 0.25          # the middle of a glyph box: this share is trimmed off each side before testing a clip
MAX_CLIP_POINTS = 2000   # a clip outline with more corners than this is not tested point by point
INK_TRIM = 0.08      # a clip may graze this share of a letter's ink box on each side
CLIP_GRID = 9        # test points across a letter's ink box, each way
CLIP_AREA = 0.9      # one part of a clip outline must cover this share of the letter's ink box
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
    if kind == "Lab" and vals:
        return vals[0] / 100.0            # L runs from 0 (black) to 100 (white)
    return None


def is_white(kind: str, vals: list[float]) -> bool:
    if kind == "DeviceGray" and len(vals) == 1:
        return vals[0] >= 0.999
    if kind == "DeviceRGB" and len(vals) == 3:
        return min(vals) >= 0.999
    if kind == "DeviceCMYK" and len(vals) == 4:
        return max(vals) <= 0.001
    if kind == "Lab" and vals:
        return vals[0] >= 99.9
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


def tint_colour(cs_def, tints: list[float]) -> tuple[str, list[float]] | None:
    """The colour a Separation or DeviceN tint really paints, through its tint function into the alternate space:
    (kind, values 0..1), or None if unknown. The colorant /None paints nothing, so it counts as white."""
    try:
        names = cs_def[1].get_object()
        names = [str(n) for n in (names if isinstance(names, ArrayObject) else [names])]
        if names and all(n == "/None" for n in names):
            return ("DeviceGray", [1.0])
        if names == ["/All"]:
            return ("DeviceGray", [1.0 - tints[0]]) if tints else None
        kind = _base_kind(cs_def[2])
        n = _COMPONENTS.get(kind)
        out = run_function(cs_def[3], tints)
        if n is None or out is None or len(out) < n:
            return None
        return kind, [min(1.0, max(0.0, v)) for v in out[:n]]
    except (IndexError, KeyError, TypeError, ValueError, AttributeError, ZeroDivisionError, OverflowError):
        return None


def run_function(fn, args: list[float]) -> list[float] | None:
    """A PDF function (types 2, 3 and 4) on its inputs; None for a type the reader does not work out (0)."""
    fn = fn.get_object() if hasattr(fn, "get_object") else fn
    if isinstance(fn, ArrayObject):                    # one function per output
        outs = [run_function(f, args) for f in fn]
        return None if any(o is None for o in outs) else [o[0] for o in outs]
    if not isinstance(fn, DictionaryObject):
        return None
    domain = [float(v) for v in fn.get("/Domain", [])]
    args = [min(domain[2 * i + 1], max(domain[2 * i], a)) if 2 * i + 1 < len(domain) else a
            for i, a in enumerate(args)]
    kind = int(fn.get("/FunctionType", -1))
    if kind == 2:
        c0 = [float(v) for v in fn.get("/C0", [0.0])]
        c1 = [float(v) for v in fn.get("/C1", [1.0])]
        t = args[0] ** float(fn.get("/N", 1))
        out = [a + t * (b - a) for a, b in zip(c0, c1)]
    elif kind == 3:
        out = _stitch(fn, args[0], domain)
    elif kind == 4:
        out = calculator(fn.get_data(), args)
    else:
        return None
    if out is None:
        return None
    rng = [float(v) for v in fn.get("/Range", [])]
    return [min(rng[2 * i + 1], max(rng[2 * i], v)) if 2 * i + 1 < len(rng) else v for i, v in enumerate(out)]


def _stitch(fn, x: float, domain: list[float]) -> list[float] | None:
    funcs = fn["/Functions"].get_object()
    bounds = [float(v) for v in fn.get("/Bounds", [])]
    encode = [float(v) for v in fn["/Encode"]]
    edges = [domain[0]] + bounds + [domain[1]]
    k = next((i for i, b in enumerate(bounds) if x < b), len(bounds))
    lo, hi = edges[k], edges[k + 1]
    e0, e1 = encode[2 * k], encode[2 * k + 1]
    t = e0 if hi == lo else e0 + (x - lo) * (e1 - e0) / (hi - lo)
    return run_function(funcs[k], [t])


_CALC_STEPS = 10_000      # a calculator program longer than this is not trusted


def calculator(code: bytes, args: list[float]) -> list[float] | None:
    """A PostScript calculator function (type 4): the small stack language PDF allows. None if it fails."""
    tokens = re.findall(rb"[{}]|[^\s{}]+", code)
    pos = 0

    def block() -> list:
        nonlocal pos
        out: list = []
        while pos < len(tokens):
            tok = tokens[pos]
            pos += 1
            if tok == b"{":
                out.append(block())
            elif tok == b"}":
                return out
            else:
                out.append(tok)
        return out
    try:
        program = block()
        program = program[0] if len(program) == 1 and isinstance(program[0], list) else program
        stack: list = list(args)
        steps = [0]
        _calc_run(program, stack, steps)
        return [float(v) for v in stack]
    except (IndexError, KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError, RecursionError):
        return None


def _calc_run(program: list, st: list, steps: list) -> None:
    ops = _CALC_OPS
    for item in program:
        steps[0] += 1
        if steps[0] > _CALC_STEPS:
            raise ValueError("calculator program too long")
        if isinstance(item, list):
            st.append(item)
        elif item in (b"if", b"ifelse"):
            if item == b"if":
                body, cond = st.pop(), st.pop()
                if cond:
                    _calc_run(body, st, steps)
            else:
                no, yes, cond = st.pop(), st.pop(), st.pop()
                _calc_run(yes if cond else no, st, steps)
        elif item in ops:
            ops[item](st)
        elif item == b"true" or item == b"false":
            st.append(item == b"true")
        else:
            st.append(float(item))


def _two(f):
    def op(st):
        b, a = st.pop(), st.pop()
        st.append(f(a, b))
    return op


def _one(f):
    def op(st):
        st.append(f(st.pop()))
    return op


def _roll(st):
    j, n = int(st.pop()), int(st.pop())
    if n:
        top = st[-n:]
        j %= n
        st[-n:] = top[-j:] + top[:-j] if j else top


def _copy(st):
    n = int(st.pop())
    if n:
        st.extend(st[-n:])


def _index(st):
    n = int(st.pop())
    st.append(st[-1 - n])


_CALC_OPS = {
    b"add": _two(lambda a, b: a + b), b"sub": _two(lambda a, b: a - b), b"mul": _two(lambda a, b: a * b),
    b"div": _two(lambda a, b: a / b), b"idiv": _two(lambda a, b: float(int(a / b))),
    b"mod": _two(lambda a, b: float(math.fmod(int(a), int(b)))),
    b"exp": _two(lambda a, b: a ** b), b"atan": _two(lambda a, b: math.degrees(math.atan2(a, b)) % 360),
    b"eq": _two(lambda a, b: a == b), b"ne": _two(lambda a, b: a != b), b"gt": _two(lambda a, b: a > b),
    b"ge": _two(lambda a, b: a >= b), b"lt": _two(lambda a, b: a < b), b"le": _two(lambda a, b: a <= b),
    b"and": _two(lambda a, b: a and b if isinstance(a, bool) else float(int(a) & int(b))),
    b"or": _two(lambda a, b: a or b if isinstance(a, bool) else float(int(a) | int(b))),
    b"xor": _two(lambda a, b: a != b if isinstance(a, bool) else float(int(a) ^ int(b))),
    b"bitshift": _two(lambda a, b: float(int(a) << int(b) if b >= 0 else int(a) >> -int(b))),
    b"neg": _one(lambda a: -a), b"abs": _one(abs), b"sqrt": _one(math.sqrt),
    b"ceiling": _one(lambda a: float(math.ceil(a))), b"floor": _one(lambda a: float(math.floor(a))),
    b"round": _one(lambda a: float(math.floor(a + 0.5))), b"truncate": _one(lambda a: float(int(a))),
    b"cvi": _one(lambda a: float(int(a))), b"cvr": _one(float),
    b"sin": _one(lambda a: math.sin(math.radians(a))), b"cos": _one(lambda a: math.cos(math.radians(a))),
    b"ln": _one(math.log), b"log": _one(math.log10),
    b"not": _one(lambda a: (not a) if isinstance(a, bool) else float(~int(a))),
    b"pop": lambda st: st.pop(), b"exch": lambda st: st.extend([st.pop(), st.pop()]),
    b"dup": lambda st: st.append(st[-1]),
    b"copy": _copy,
    b"index": _index,
    b"roll": _roll,
}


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


def clip_test(box: Box, clip: Box | None, outlines, ink_box: Box | None = None) -> str:
    """'in' when the letter's ink (or, when its ink box is not known, the middle of its box) is wholly inside every
    clip, else 'unsure' (part or all of it is cut). A clip that cuts the top bar off a 7 leaves a different mark."""
    if ink_box is not None and ink_box[2] > ink_box[0] and ink_box[3] > ink_box[1]:
        dx, dy = (ink_box[2] - ink_box[0]) * INK_TRIM, (ink_box[3] - ink_box[1]) * INK_TRIM
        test = (ink_box[0] + dx, ink_box[1] + dy, ink_box[2] - dx, ink_box[3] - dy)
        steps = range(CLIP_GRID) if outlines else (0, CLIP_GRID - 1)      # a plain box clip only needs the corners
        pts = [(test[0] + (test[2] - test[0]) * i / (CLIP_GRID - 1), test[1] + (test[3] - test[1]) * j / (CLIP_GRID - 1))
               for i in steps for j in steps]
    else:
        test, pts = None, core_points(box)
    if clip is not None:
        cx0, cy0, cx1, cy1 = clip
        if not all(cx0 <= x <= cx1 and cy0 <= y <= cy1 for x, y in pts):
            return "unsure"
    for polys, even_odd in outlines:
        if polys is None:
            return "unsure"               # too many corners, or the outline of letters: cannot be tested
        if not all(_inside_polys(p, polys, even_odd) for p in pts):
            return "unsure"
        if test is not None and max(_area_in(poly, test) for poly in polys) < CLIP_AREA * _box_area(test):
            return "unsure"               # many small pieces can sit on every test point and still hide the letter
    return "in"


def _box_area(box: Box) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])


def _area_in(poly, box: Box) -> float:
    """Area of one closed outline inside a box (Sutherland-Hodgman)."""
    pts = list(poly)
    for edge in range(4):
        if not pts:
            return 0.0
        out = []
        for k in range(len(pts)):
            a, b = pts[k - 1], pts[k]
            ina, inb = _keeps(a, box, edge), _keeps(b, box, edge)
            if inb:
                if not ina:
                    out.append(_cross(a, b, box, edge))
                out.append(b)
            elif ina:
                out.append(_cross(a, b, box, edge))
        pts = out
    n = len(pts)
    return abs(sum(pts[k][0] * pts[(k + 1) % n][1] - pts[(k + 1) % n][0] * pts[k][1] for k in range(n))) / 2


def _keeps(p: Point, box: Box, edge: int) -> bool:
    return (p[0] >= box[0], p[0] <= box[2], p[1] >= box[1], p[1] <= box[3])[edge]


def _cross(a: Point, b: Point, box: Box, edge: int) -> Point:
    if edge < 2:
        x = box[0] if edge == 0 else box[2]
        t = (x - a[0]) / (b[0] - a[0])
        return (x, a[1] + t * (b[1] - a[1]))
    y = box[1] if edge == 2 else box[3]
    t = (y - a[1]) / (b[1] - a[1])
    return (a[0] + t * (b[0] - a[0]), y)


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
    return (px - qx) * (px - qx) + (py - qy) * (py - qy) <= reach * reach


_UNDRAWN_WITHOUT_PICTURE = ("/Link", "/Popup")   # notes a viewer draws nothing for when they bring no picture
_NOTE_POINTS = ("/InkList", "/Vertices", "/L", "/QuadPoints")


def note_boxes(page) -> list[Box]:
    """Boxes of the notes (annotations) a viewer draws on top of the page and does not hide. A note without its own
    picture still shows: viewers draw squares, circles, ink lines and form values from the note's own numbers."""
    out = []
    annots = page.get("/Annots")
    try:
        annots = annots.get_object() if annots is not None else []
        for ref in annots:
            a = ref.get_object()
            flags = int(a.get("/F", 0))
            ap = a.get("/AP")
            has_picture = ap is not None and "/N" in ap.get_object()
            if flags & 2 or flags & 32 or not has_picture and str(a.get("/Subtype")) in _UNDRAWN_WITHOUT_PICTURE:
                continue                  # hidden, not shown on screen, or nothing to draw
            x0, y0, x1, y1 = (float(v) for v in a["/Rect"])
            xs, ys = [x0, x1], [y0, y1]
            for key in _NOTE_POINTS if not has_picture else ():
                xs, ys = _note_points(a.get(key), xs, ys)
            out.append((min(xs), min(ys), max(xs), max(ys)))
    except (KeyError, TypeError, ValueError, AttributeError):
        return out
    return out


def _note_points(value, xs: list[float], ys: list[float]) -> tuple[list[float], list[float]]:
    """Add the points a note draws through (they may reach past its box)."""
    if value is None:
        return xs, ys
    value = value.get_object()
    flat = []
    for v in value:
        v = v.get_object()
        flat += [float(n) for n in v] if isinstance(v, list) else [float(v)]
    return xs + flat[0::2], ys + flat[1::2]

