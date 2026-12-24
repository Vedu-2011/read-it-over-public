"""Spots on a page that look like a line of math or words but hold no letters: signs drawn as small shapes, and
small pictures of black writing on white. The reader reads letters, so it cannot read these, and the teacher has to
be told where they are.

A check beside the engine. It only looks: no reading and no byte of the PDF depends on it. It would rather stay
quiet than point at a logo, a bullet or a piece of a graph, because a teacher stops looking after a few false alarms.
Pure Python and numpy, so it runs in the browser. Coordinates are PDF points, origin bottom-left.
"""
from __future__ import annotations

import re
import zlib

import numpy as np

from engine.drawings import unread_drawings

# ---- one drawn sign
SIGN_H = (2.0, 26.0)       # a drawn letter, digit or sign is this tall (points)
SIGN_W = (0.6, 32.0)       # and this wide
SIGN_POINTS = 9            # a real letter's outline has at least this many points; a box or an arrow head has fewer
DOT_POINTS = 13            # a filled circle has this many: a bullet or a counter
DOT_W = 3.0                # a small dot between signs
MINUS_W = 16.0             # a thin bar up to this wide may be a minus sign
BAR_W = 160.0              # and up to this wide a fraction bar
ONE_PATH_H = 45.0          # a whole expression drawn as one path is at most this tall
ONE_PATH_POINTS = 12       # with at least this many points for each sign in it
# ---- signs that belong together
APART = 1.1                # signs on one line are at most this far apart, in letter heights
SAME_LINE = 0.4            # and share this much of their height
NEAR_BAR = 1.0             # the top and bottom of a fraction are this close to its bar, in letter heights
TABLE = 480.0              # a line of a table or a number line is at most this long (points)
LABELS = 14.0              # and its words and numbers are this close to it
ALONE_POINTS = 20          # a sign that stands alone needs this many points,
LIKE = 0.3                 # and other drawn math on the page whose letters are this close to its size
# ---- where I stay quiet
BESIDE = 54.0              # words this close to a graph are its labels (points)
BUSY = 3                   # this many curves around a sign: it is part of a picture
EDGE = 0.055               # the top and bottom of a page hold page numbers and logos
# ---- small pictures
PIC_H = (7.0, 64.0)
PIC_W = (8.0, 330.0)
PIC_PIXELS = 300_000       # a small picture with more pixels than this is a photo, and slow to open
PIC_MANY = 40              # more small pictures than this: tiles or icons
PIC_WORK = 1_500_000       # after this much work, about 0.1 s in a browser, no more pictures on the page are opened
PIC_MOST = 4_000_000       # one that takes more than this by itself is an odd shape, and never opened
BLOCK = 256                # this many boxes are compared with their neighbours at a time
COLOR = 40                 # red, green and blue this far apart: a colored pixel


def unread_spots(page, pdf_page=None, readings=(), drawings=None) -> list[dict]:
    """[{"bbox": [x0, y0, x1, y1], "kind": "drawn" | "picture"}] for one page, top to bottom. `drawings` is what
    engine.drawings.unread_drawings said, when the caller has it already."""
    if page.broken or not any(g.visible for g in page.glyphs):
        return []                                        # the page says so itself: I can't read any of it
    marks = [ln for ln in page.lines + page.drawn if ln.visible]
    if not marks and not page.images:
        return []
    typed = _middles([g.bbox for g in page.glyphs if g.visible and (g.ch is None or g.ch.strip())])
    points = [_sign(ln) for ln in marks]
    curves = np.array([_is_art(ln, n) for ln, n in zip(marks, points)], dtype=bool)
    boxes = _boxes([ln.bbox for ln in marks])
    art = boxes[curves]
    if drawings is None:
        drawings = unread_drawings(page, readings)
    figures = [_wider(d["bbox"], BESIDE) for d in drawings if _is_figure(d["bbox"], marks, points, curves, boxes)]
    drawn = [b for b, tall in _drawn(marks, points, typed) if _meeting(_wider(b, tall), art) < BUSY]
    spots = [(b, "drawn") for b in _whole_tables(drawn, marks, points, typed)]
    left, y0, right, y1 = _shown(page, pdf_page)
    across = _on_its_side(pdf_page)                      # a turned page has its top and bottom at the sides
    low, high = (left, right) if across else (y0, y1)
    low, high = low + EDGE * (high - low), high - EDGE * (high - low)
    edge = (left, right) if not across else (y0, y1)
    taken = figures + [r["bbox"] for r in readings]

    def inside(b):
        return b[1 - across] > low and b[3 - across] < high and b[across] >= edge[0] - 1 and b[2 + across] <= edge[1] + 1 \
            and not any(_covers(q, b) for q in taken)
    keep = [(b, k) for b, k in spots if inside(b)]
    keep += [(b, "picture") for b in _pictures(page, pdf_page, typed, inside)]
    if keep:
        said = _in_words(pdf_page)
        keep = [(b, k) for b, k in keep if not any(_covers(q, b) for q in said)]
    keep.sort(key=lambda s: (-s[0][3], s[0][0]))
    return [{"bbox": [round(float(v), 2) for v in b], "kind": k} for b, k in keep]


def _in_words(pdf_page) -> list[tuple]:
    """Where the file's own reading tags already give a drawing its words. Raw LaTeX in a tag is code, not words, so a
    spot with only that is still reported. A tag tree I can't follow counts as none."""
    try:
        root = pdf_page.pdf.root_object["/StructTreeRoot"]
        tags = _number(root["/ParentTree"], int(pdf_page["/StructParents"])).get_object()
    except Exception:  # noqa: BLE001 - no tags, or a broken tree
        return []
    boxes, seen = [], set()
    for ref in tags:
        for _ in range(4):                               # the words may be on a tag a few steps up
            try:
                tag = ref.get_object()
                if id(tag) in seen or "/S" not in tag:
                    break
                seen.add(id(tag))
                words = str(tag.get("/Alt") or tag.get("/ActualText") or "")
                looks = tag["/A"].get_object() if "/A" in tag else []
                for look in looks if isinstance(looks, list) else [looks]:
                    box = look.get_object().get("/BBox") if words.strip() and "\\" not in words else None
                    if box:
                        x0, y0, x1, y1 = (float(v) for v in box.get_object())
                        boxes.append(_wider((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), 3.0))
                ref = tag["/P"]
            except Exception:  # noqa: BLE001 - one damaged tag never hides the others
                break
    return boxes


def _number(tree, key):
    """One entry of a PDF number tree."""
    node = tree.get_object()
    if "/Nums" in node:
        flat = node["/Nums"].get_object()
        return next(v for k, v in zip(flat[::2], flat[1::2]) if int(k.get_object()) == key)
    for kid in node["/Kids"].get_object():
        kid = kid.get_object()
        low, high = kid["/Limits"].get_object()
        if int(low) <= key <= int(high):
            return _number(kid, key)
    raise KeyError(key)


def _is_art(ln, points) -> bool:
    """A curve or a piece of a picture: not a letter, and not a straight line, a box or a shaded panel."""
    return ln.kind == "path" or (ln.kind == "shape" and len(ln.points) > 5 and not points)


def _is_figure(box, marks, points, curves, boxes) -> bool:
    """A graph, a map, a photo frame: the page already asks the teacher to look at it. A shaded panel with drawn math in
    it, or a drawn equation with an answer line, is not one: nearly all it holds is signs."""
    x, y = _middles(boxes)
    inside = np.flatnonzero((box[0] <= x) & (x <= box[2]) & (box[1] <= y) & (y <= box[3]))
    signs = sum(1 for k in inside if points[k] and marks[k].kind == "shape")
    other = sum(1 for k in inside if curves[k] or marks[k].kind in ("vbar", "bar"))
    return not signs or other > max(3, signs / 4)


# ------------------------------------------------------------------ signs drawn as shapes

def _drawn(marks, points, typed) -> list[tuple]:
    """[(box, height of its tallest sign)] for every run of drawn signs."""
    signs, bars = [], []
    for ln, n in zip(marks, points):
        bar = ln.kind == "hbar" and ln.bbox[2] - ln.bbox[0] <= BAR_W
        if (n is None and not bar) or _printed_on(ln.bbox, typed):
            continue
        if bar:
            bars.append(ln.bbox)
        if n is not None:
            signs.append((ln.bbox, n, ln.bbox[3] - ln.bbox[1]))
    if not any(n for _, n, _ in signs):
        return []
    groups = _join_lines(_fractions(signs, bars))
    real = [g for g in groups if g.strong >= 2]
    sizes = np.array([g.letter for g in real])
    real += [g for g in groups if g.strong == 1 and g.points >= ALONE_POINTS and
             (np.abs(g.letter - sizes) <= LIKE * sizes).any()]
    return [(g.box, g.letter) for g in real]


def _whole_tables(spots, marks, points, typed) -> list[tuple]:
    """A table or a number line with no typed letter in it is one drawing: one spot, not one for each number."""
    ruled = [ln.bbox for ln, n in zip(marks, points) if ln.kind in ("hbar", "vbar") and n is None
             and max(_size(ln.bbox)) <= TABLE]
    if len(ruled) < 3 or len(spots) < 3:
        return spots
    lines = [Group([(b, 0, 0)]) for b in ruled]
    box = _boxes([_wider(b, 1.0) for b in ruled])

    def touch(a, b):
        return (box[a, 0] < box[b, 2]) & (box[b, 0] < box[a, 2]) & (box[a, 1] < box[b, 3]) & (box[b, 1] < box[a, 3])
    for frame in _merge(lines, _pairs(box, touch)):
        if len(frame.signs) < 3:
            continue
        around = _wider(frame.box, LABELS)
        within = [b for b in spots if _covers(around, b)]
        if len(within) < 3:
            continue
        whole = _around([frame.box, *within])
        if not _printed_on(whole, typed):
            spots = [b for b in spots if b not in within] + [whole]
    return spots


def _sign(ln) -> int | None:
    """How many points a drawn letter's outline has; 0 for a mark that only ties signs together (a minus, a times dot,
    a letter of straight strokes such as l, E or T); None for anything else."""
    w, h = _size(ln.bbox)
    if ln.kind == "hbar":
        return 0 if w <= MINUS_W else None
    if ln.kind == "shape":
        if max(w, h) <= DOT_W and len(ln.points) <= DOT_POINTS + 1:
            return 0
        if _is_sign(ln):
            return len(ln.points)
        if SIGN_H[0] <= h <= SIGN_H[1] and w <= 1.2 * h:
            return 0
    return len(ln.points) if ln.kind in ("shape", "big") and _signs_in_path(ln) else None


class Group:
    def __init__(self, signs):
        self.signs = signs
        self.box = _around([s[0] for s in signs])
        self.strong = sum(1 for s in signs if s[1])
        self.points = sum(s[1] for s in signs)
        self.letter = max((s[2] for s in signs if s[1]), default=max(s[2] for s in signs))   # height of its tallest letter


def _is_sign(ln) -> bool:
    w, h = _size(ln.bbox)
    n = len(ln.points)
    if not (SIGN_H[0] <= h <= SIGN_H[1] and SIGN_W[0] <= w <= SIGN_W[1]) or n < SIGN_POINTS:
        return False
    return not (n <= DOT_POINTS + 1 and abs(w - h) < 0.12 * max(w, h))


def _signs_in_path(ln) -> int:
    """How many signs stand side by side in one path: a whole expression drawn at once. 0 when it is something else."""
    w, h = _size(ln.bbox)
    if not (5.0 <= h <= ONE_PATH_H) or w < h or len(ln.points) < 2 * ONE_PATH_POINTS:
        return 0
    xs = sorted(p[0] for p in ln.points)
    cuts = [k for k in range(1, len(xs)) if xs[k] - xs[k - 1] > 0.06 * h]
    n = len(cuts) + 1
    return n if n >= 2 and len(xs) >= ONE_PATH_POINTS * n and w <= 2.5 * h * n else 0


def _join_lines(groups) -> list:
    """Groups side by side on one line become one, again and again until nothing more joins."""
    while len(groups) > 1:
        box = _boxes([g.box for g in groups])
        letter = np.array([g.letter for g in groups])
        strong = np.where([g.strong > 0 for g in groups], letter, 0.0)
        high = box[:, 3] - box[:, 1]

        def near(a, b):
            tall = np.maximum(strong[a], strong[b])
            apart = np.maximum(box[a, 0], box[b, 0]) - np.minimum(box[a, 2], box[b, 2])
            share = np.minimum(box[a, 3], box[b, 3]) - np.maximum(box[a, 1], box[b, 1])
            return (apart <= APART * tall) & (share >= SAME_LINE * np.minimum(high[a], high[b])) & \
                (np.maximum(letter[a], letter[b]) <= 1.6 * tall)             # a tall box is no letter of this line
        joined = _merge(groups, _pairs(box, near))
        if len(joined) == len(groups):
            break
        groups = joined
    return groups


def _fractions(signs, bars) -> list:
    """Every sign on its own, but a fraction's top, bar and bottom together."""
    groups = [Group([s]) for s in signs]
    box = _boxes([s[0] for s in signs])
    mid, high = (box[:, 0] + box[:, 2]) / 2, box[:, 3] - box[:, 1]
    strong = np.array([s[1] > 0 for s in signs])
    sign = strong | (high >= DOT_W)                      # a 1 can be one straight stroke
    pairs = []
    for bar in bars:
        on = sign & (bar[0] - 2 <= mid) & (mid <= bar[2] + 2)
        over, under = box[:, 1] - bar[3], bar[1] - box[:, 3]
        top = np.flatnonzero(on & (over >= -1) & (over <= NEAR_BAR * high))
        low = np.flatnonzero(on & (under >= -1) & (under <= NEAR_BAR * high))
        if len(top) and len(low) and strong[np.concatenate((top, low))].any():
            groups.append(Group([(bar, 0, bar[3] - bar[1])]))
            pairs += [(k, len(groups) - 1) for k in (*top, *low)]
    return _merge(groups, pairs)


def _pairs(box, near) -> list[tuple[int, int]]:
    """Every two boxes `near` says belong together. They must share some height, so each box is only compared with the
    ones at its own height: a page with thousands of signs stays quick and takes little memory."""
    order = np.argsort(box[:, 1], kind="stable")
    bottom, top = box[order, 1], box[order, 3]
    pairs = []
    for at in range(0, len(order), BLOCK):
        to = min(at + BLOCK, len(order))
        end = int(np.searchsorted(bottom, top[at:to].max(), side="right"))
        a, b = order[at:to], order[at:end]
        i, j = np.nonzero(np.triu(near(a[:, None], b[None]), 1))
        pairs += zip(a[i].tolist(), b[j].tolist())
    return pairs


def _merge(groups, pairs) -> list:
    home = list(range(len(groups)))

    def root(k):
        while home[k] != k:
            home[k] = home[home[k]]
            k = home[k]
        return k
    for a, b in pairs:
        home[root(int(a))] = root(int(b))
    kin = {}
    for k, g in enumerate(groups):
        kin.setdefault(root(k), []).append(g)
    return [own[0] if len(own) == 1 else Group([s for g in own for s in g.signs]) for own in kin.values()]


# ------------------------------------------------------------------ small pictures of writing

def _pictures(page, pdf_page, typed, inside) -> list[tuple]:
    small = [im for im in page.images if PIC_H[0] <= im.bbox[3] - im.bbox[1] <= PIC_H[1]
             and PIC_W[0] <= im.bbox[2] - im.bbox[0] <= PIC_W[1] and not _printed_on(im.bbox, typed)]
    if pdf_page is None or not small or len(small) > PIC_MANY:
        return []
    streams, drawn = {}, {}                              # each picture once, and all the places it is drawn
    for im in small:
        if not inside(im.bbox):
            continue                                     # a logo at the top of the page
        try:
            name, xo = _picture(page, pdf_page, im, streams)
            if _is_plain(xo):
                drawn.setdefault((im.op.stream, name), (int(xo["/Width"]) * int(xo["/Height"]), xo, []))[2].append(im.bbox)
        except Exception:                                # a picture this check cannot open is left alone
            continue
    out, work, opened = [], [PIC_WORK], []
    for _, xo, boxes in sorted(drawn.values(), key=lambda d: d[0]):                       # the small ones are quick
        try:
            try:
                grey = _pixels(xo, work)
                writing = grey is not None and _is_writing(grey)
                opened.append((*_size(boxes[0]), writing))
            except _TooMuch:                             # to leave it out would make the count wrong, and nothing would say so
                like = {yes for w, h, yes in opened if _alike(_size(boxes[0]), (w, h))}
                writing = like.pop() if len(like) == 1 else \
                    _seems_writing(xo) or "/SMask" in xo and _seems_writing(xo["/SMask"].get_object())
        except Exception:
            continue
        out += boxes if writing else []
    return out


def _alike(one, two) -> bool:
    """About the same shape and size on the page, as the fractions on one worksheet are."""
    (w, h), (w2, h2) = one, two
    return max(h, h2) <= 1.5 * min(h, h2) and max(w * h2, w2 * h) <= 1.3 * min(w * h2, w2 * h)


def _filters(xo) -> list:
    filters = xo.get("/Filter", [])
    return [filters] if isinstance(filters, str) else list(filters)


def _is_plain(xo) -> bool:
    """Small enough to open, and no photo (JPEG)."""
    return int(xo["/Width"]) * int(xo["/Height"]) <= PIC_PIXELS and all(f == "/FlateDecode" for f in _filters(xo))


def _seems_writing(xo) -> bool:
    """A rough look at a picture without putting its bytes back, for a page with more pictures than I have time for. The
    packed bytes are 0 where nothing changes, so the paper between the letters is empty and the edges of the letters are not."""
    w, h, filters = int(xo["/Width"]), int(xo["/Height"]), _filters(xo)
    if not _is_plain(xo) or not _opens_small(xo, filters, 4 * (w + 1) * h):
        return False
    how = xo.get("/DecodeParms")
    how = how.get_object() if hasattr(how, "get_object") else how
    how = how[0].get_object() if isinstance(how, list) and how else how
    slow = bool(filters) and isinstance(how, dict) and int(how.get("/Predictor", 1)) >= 10
    data = np.frombuffer(zlib.decompressobj().decompress(xo._data) if filters else xo.get_data(), dtype=np.uint8)
    rows = data[: len(data) // h * h].reshape(h, -1)
    plain, rows = (rows[:, 0] == 0, rows[:, 1:]) if slow else (np.ones(h, bool), rows)
    if rows.shape[1] < w:                                # less than a byte for each pixel
        rows = np.unpackbits(rows, axis=1)
    deep = rows.shape[1] // w
    rows = rows[:, : w * deep]
    edge = rows[:, deep:] != 0                           # the first row and column have nothing before them
    edge[plain] = rows[plain, deep:] != rows[plain, :-deep]
    edge = edge[1:]
    ink = edge[:, ::deep].copy()
    for k in range(1, deep):
        ink |= edge[:, k::deep]
    if not 0.002 <= ink.mean() <= 0.35:
        return False
    return _reads_as_writing(ink)


class _TooMuch(Exception):
    """The page's share of work for opening pictures is used up."""


def _spend(work, cost):
    if work[0] <= 0:
        raise _TooMuch
    work[0] -= cost


def _picture(page, pdf_page, im, streams):
    """The picture's name and object. The names are read off the page's raw drawing steps, in order: reading every step
    again would take as long as reading the page did."""
    if im.op.stream not in streams:
        res, content = pdf_page["/Resources"].get_object(), pdf_page["/Contents"].get_object()
        for name in im.op.stream:
            content = res["/XObject"][name].get_object()
            res = content.get("/Resources", res).get_object()
        parts = content if isinstance(content, list) else [content]
        raw = b"\n".join(p.get_object().get_data() for p in parts)
        objects = res["/XObject"].get_object()
        names = [n for n in ("/" + m.decode("latin-1") for m in re.findall(rb"/([^\s/<>\[\]()]+)\s+Do\b", raw))
                 if n in objects and objects[n].get_object().get("/Subtype") == "/Image"]
        streams[im.op.stream] = names, objects
    names, objects = streams[im.op.stream]
    mine = [i for i in page.images if i.op.stream == im.op.stream]              # in the order they are drawn
    if len(names) != len(mine):              # some were left out or drawn twice: I can't tell which is which
        raise ValueError("pictures do not line up")
    name = names[next(k for k, i in enumerate(mine) if i is im)]
    return name, objects[name].get_object()


def _pixels(xo, work):
    """The picture as an array of 0 (black) to 255 (white), or None when it is not a plain one: a photo (JPEG), or a
    picture in color. A see-through picture is laid on white paper. `work` is what is left of PIC_WORK on this page."""
    grey = _grid(xo, work)
    if grey is None or "/SMask" not in xo:
        return grey
    mine = [1]                                           # a picture that was begun is finished
    mask = _grid(xo["/SMask"].get_object(), mine)
    work[0] -= 1 - mine[0]
    if mask is None:
        return None
    if mask.shape != grey.shape:                          # the black sheet under a mask is often one pixel
        if grey.min() != grey.max():
            return None
        grey = np.full(mask.shape, grey.flat[0])
    return 255 - (255 - grey) * (mask / 255)


def _grid(xo, work):
    w, h = int(xo["/Width"]), int(xo["/Height"])
    if not _is_plain(xo):
        return None
    filters = _filters(xo)
    _spend(work, w * h // 2)
    if not _opens_small(xo, filters, 4 * (w + 1) * h):
        return None
    bits = 1 if getattr(xo.get("/ImageMask"), "value", False) else int(xo["/BitsPerComponent"])   # pypdf's false is truthy
    if bits not in (1, 2, 4, 8):
        return None
    data = _unpacked(xo, filters, work)
    if data is None:
        return None
    space = xo.get("/ColorSpace", "/DeviceGray")
    space = space.get_object() if hasattr(space, "get_object") else space
    table = None
    if isinstance(space, list) and space[0] == "/Indexed":
        table = space[3].get_object()
        if hasattr(table, "get_data") and not _opens_small(table, None, 1024):
            return None
        table = np.frombuffer(table.get_data() if hasattr(table, "get_data") else _raw(table), dtype=np.uint8)
        space = space[1].get_object() if hasattr(space[1], "get_object") else space[1]
    if isinstance(space, list):
        space = {1: "/DeviceGray", 3: "/DeviceRGB"}.get(int(space[1].get_object()["/N"])) if space[0] == "/ICCBased" else \
            {"/CalGray": "/DeviceGray", "/CalRGB": "/DeviceRGB"}.get(space[0])
    deep = {"/DeviceGray": 1, "/DeviceRGB": 3}.get(space)
    if deep is None:
        return None
    many = 1 if table is not None else deep
    row = (w * many * bits + 7) // 8
    data = data[: row * h].reshape(h, row)
    if bits < 8:
        data = np.unpackbits(data, axis=1).reshape(h, -1, bits) @ (1 << np.arange(bits)[::-1])
    data = data[:, : w * many]
    if table is not None:
        table = table[: len(table) // deep * deep].reshape(-1, deep)
        px = table[np.minimum(data, len(table) - 1)]
    else:
        px = data.reshape(h, w, deep)
        if bits < 8:
            px = px * (255.0 / ((1 << bits) - 1))
    if [float(v) for v in xo.get("/Decode", [0, 1])][:2] == [1.0, 0.0]:
        px = 255 - px
    if deep == 1:
        return px[:, :, 0].astype(float)
    r, g, b = px[:, :, 0], px[:, :, 1], px[:, :, 2]      # one color at a time: over the short side numpy is slow
    grey = (r.astype(float) + g + b) / 3
    far = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    if (far > COLOR).sum() > 0.2 * (grey < 200).sum():
        return None
    return grey


def _opens_small(xo, filters, size) -> bool:
    """Unpacked it is about as big as it says. A few bytes can unpack to gigabytes, and that would take the tab down."""
    if filters is None:
        filters = _filters(xo)
    if not filters:
        return True
    if filters != ["/FlateDecode"]:
        return False
    packed = zlib.decompressobj()
    packed.decompress(xo._data, size + 1024)            # what pypdf holds before it unpacks anything
    return not packed.unconsumed_tail


def _unpacked(xo, filters, work):
    """The picture's bytes, or None when they are packed a way hardly anyone uses.
    pypdf puts a row kept as the difference from the bytes beside it back one byte at a time, which takes seconds on a page
    of screenshots. Here all the bytes that wait for nothing but bytes already done go at once: one slanted line of the
    picture after another."""
    how = xo.get("/DecodeParms")
    how = how.get_object() if hasattr(how, "get_object") else how
    how = how[0].get_object() if isinstance(how, list) and how else how
    kind = int(how.get("/Predictor", 1)) if filters and isinstance(how, dict) else 1
    if kind == 1:
        return np.frombuffer(xo.get_data(), dtype=np.uint8)
    bits = int(how.get("/Colors", 1)) * int(how.get("/BitsPerComponent", 8))
    size, deep = (int(how.get("/Columns", 1)) * bits + 7) // 8, (bits + 7) // 8
    data = np.frombuffer(zlib.decompressobj().decompress(xo._data), dtype=np.uint8)
    if kind < 10 or size % deep:
        return None
    h, w = len(data) // (size + 1), size // deep
    data = data[: h * (size + 1)].reshape(h, size + 1)
    how = data[:, 0]
    if not how.any():
        return data[:, 1:].reshape(-1)
    if (how <= 2).all() and not (how == 1).any():        # only from the row above
        start = np.maximum.accumulate(np.where(how == 0, np.arange(h), 0))
        sums = np.vstack([np.zeros((1, size), np.int64), np.cumsum(data[:, 1:], axis=0, dtype=np.int64)])
        return ((sums[1:] - sums[start]) & 255).astype(np.uint8).reshape(-1)
    rows = data[:, 1:].reshape(h, w, deep)
    same = deep == 3 and (rows == rows[:, :, :1]).all()  # black on white kept as red, green and blue: one is enough
    rows, deep = (rows[:, :, :1], 1) if same else (rows, deep)
    kinds = [(k, (how == k)[:, None]) for k in (1, 2, 3, 4) if (how == k).any()]
    # measured in a browser: every slanted line takes a while, a long one longer, and longer still when the row kinds mix
    cost = (w + h) * (160 + min(w, h) * deep) * (3 + len(kinds)) // 4
    if cost > PIC_MOST or (w + h) * h * deep > 3 * PIC_MOST:         # too long, or too much memory
        return None
    work[0] -= cost
    done = np.zeros((w + h + 1, h + 1, deep), np.int16)  # done[x + y + 2, y + 1] is the byte at x, y; around it, zeros
    ys, xs = np.mgrid[:h, :w]
    slant = np.zeros((w + h - 1, h, deep), np.int16)
    slant[ys + xs, ys] = rows
    for d in range(w + h - 1):
        lo, hi = max(0, d - w + 1), min(h, d + 1)
        a, b, c = done[d + 1, lo + 1:hi + 1], done[d + 1, lo:hi], done[d, lo:hi]     # left, above, above and left
        guess = 0
        for k, on in kinds:
            if k == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                g = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
            else:
                g = a if k == 1 else b if k == 2 else (a + b) >> 1
            guess = g if len(kinds) == 1 and on.all() else np.where(on[lo:hi], g, guess)
        done[d + 2, lo + 1:hi + 1] = (slant[d, lo:hi] + guess) & 255
    whole = done[ys + xs + 2, ys + 1].astype(np.uint8)
    return (np.repeat(whole, 3, axis=2) if same else whole).reshape(-1)


def _raw(text) -> bytes:
    return text if isinstance(text, bytes) else getattr(text, "original_bytes", None) or text.encode("latin-1")


def _is_writing(grey) -> bool:
    """Dark strokes on white paper, standing apart from each other like letters, or one above the other around a bar."""
    ink = grey < 128
    dark, light = ink.mean(), (grey > 200).mean()
    if not (0.015 <= dark <= 0.35 and light >= 0.55):
        return False
    return _reads_as_writing(ink)


def _reads_as_writing(ink) -> bool:
    rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    ink = ink[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    h, w = ink.shape
    letters = _runs(ink.any(axis=0))
    if len(letters) >= 3 and w >= 1.2 * h and _differ(ink, letters):
        return True
    bands = _runs(ink.any(axis=1))
    return any(b - a <= 0.12 * h and ink[a:b].any(axis=0).mean() >= 0.7 and 0 < k < len(bands) - 1
               for k, (a, b) in enumerate(bands))


def _runs(on) -> list[tuple[int, int]]:
    edge = np.flatnonzero(np.diff(np.concatenate(([0], on.astype(int), [0]))))
    return list(zip(edge[::2], edge[1::2]))


def _differ(ink, letters) -> bool:
    """Not the same shape over and over: a row of tiles, dots or boxes is a picture."""
    return len({(b - a, int(ink[:, a:b].sum())) for a, b in letters}) >= 3


# ------------------------------------------------------------------ small helpers

def _size(b) -> tuple[float, float]:
    return b[2] - b[0], b[3] - b[1]


def _around(boxes) -> tuple:
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


def _boxes(boxes):
    return np.array(boxes, dtype=float).reshape(-1, 4)


def _middles(boxes):
    b = _boxes(boxes)
    return (b[:, 0] + b[:, 2]) / 2, (b[:, 1] + b[:, 3]) / 2


def _printed_on(b, typed) -> bool:
    """A typed letter sits on it: it is a background, a box or an underline, not a sign."""
    x, y = typed
    return bool(((b[0] <= x) & (x <= b[2]) & (b[1] <= y) & (y <= b[3])).any())


def _meeting(b, boxes) -> int:
    return int(((b[0] < boxes[:, 2]) & (boxes[:, 0] < b[2]) & (b[1] < boxes[:, 3]) & (boxes[:, 1] < b[3])).sum())


def _covers(big, b) -> bool:
    x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return big[0] <= x <= big[2] and big[1] <= y <= big[3]


def _wider(b, by) -> tuple:
    return b[0] - by, b[1] - by, b[2] + by, b[3] + by


def _on_its_side(pdf_page) -> bool:
    try:
        return pdf_page is not None and pdf_page.rotation % 180 == 90
    except Exception:  # noqa: BLE001 - a broken /Rotate: as if it had none
        return False


def _shown(page, pdf_page) -> tuple:
    """The part of the page a reader sees: the crop box."""
    m = page.mediabox
    if pdf_page is None:
        return tuple(m)
    c = [float(v) for v in pdf_page.cropbox]
    return max(m[0], c[0]), max(m[1], c[1]), min(m[2], c[2]), min(m[3], c[3])
