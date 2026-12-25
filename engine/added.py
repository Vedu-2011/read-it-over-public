"""Math a person points at because the app missed it: find the marks in their box and tag them like any other piece.

look() tells the person what sits under the box, before anything is written. fix() calls join() (their pieces go
in after the app's own), fitting() (on a page with tags, a piece that would push out one of the app's is left out),
in_order() (a drawing is read after the text above it), on_drawings() (a picture that already has a tag of its own)
and settle() (their pieces are reported apart, so the app's own counts never change).
A piece here is {"id", "page", "box": [x0, y0, x1, y1], "words", "holds"}, in PDF points. "holds" is what look() said
the piece takes. It keeps those marks and no others, whatever is added, changed or removed around it. Without it the
box is looked at again, after the pieces before it in the list.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from pypdf._codecs.core_font_metrics import CORE_FONT_METRICS
from pypdf.generic import ArrayObject, ContentStream, NameObject, NumberObject, TextStringObject

from .check import check
from .glyphs import IDENTITY, Line, OpRef, PageContent, apply, mul, read_page
from .ink import document_root
from .mathml import for_tag
from .marking import OTHER_DRAWS, PAINT, SHOW_OPS, CannotSplit, artifact_flags, scan_marked
from .rules import Box, PageMath, RegionParser
from .speech import to_speech
from .structure import _kid_list, _mcid_of, _number_tree_get
from .tree import leaf, row

SLOP = 2.0             # points a drawn mark may stick out of the box; hands are not exact
OWN_TAG = ("/Figure", "/P", "/Span")   # tags that hold only the drawing and may turn into a Formula


@dataclass
class Found:
    """What sits under one box."""
    kind: str = "nothing"                              # "marks" | "hidden" | "drawing" | "nothing"
    glyphs: list[int] = field(default_factory=list)
    lines: list[int] = field(default_factory=list)     # places in PageContent.lines
    groups: list[tuple] = field(default_factory=list)  # (operator, box) of whole pictures and drawn groups
    taken: list[dict] = field(default_factory=list)    # pieces with words that already hold marks in the box
    replaces: list[str] = field(default_factory=list)  # pieces nobody has words for, whose marks are all in added ones
    why: str | None = None                             # why it cannot go into this PDF
    bbox: list[float] | None = None
    cut: list[tuple] = field(default_factory=list)     # (operator, box) of drawings and pictures it takes a part of
    left: list[str] = field(default_factory=list)      # plain words the box only touches: their letters stay out


# ------------------------------------------------------------------ what is under the box

def _measured(page: PageContent, pdf_page, doc) -> PageContent:
    """The page with every letter where a viewer prints it. A standard font (Helvetica, Times, Courier) may come with
    no list of letter widths, and then the engine's boxes are only near the letters. That is enough to read by, but
    not to know which letters a person drew a box around. Same marks, same numbers; only the boxes are better."""
    if "added_measured" not in page.__dict__:
        page.__dict__["added_measured"] = _measure(page, pdf_page, doc)
    return page.__dict__["added_measured"] or page


def _measure(page: PageContent, pdf_page, doc) -> PageContent | None:
    fonts = (pdf_page.get("/Resources") or {}).get_object().get("/Font") if pdf_page.get("/Resources") else None
    given = []
    try:
        for name, ref in (fonts.get_object() if fonts else {}).items():
            font = ref.get_object()
            metrics = CORE_FONT_METRICS.get(str(font.get("/BaseFont", ""))[1:])
            if not metrics or "/Widths" in font or "/FirstChar" in font or font.get("/Subtype") == "/Type0":
                continue
            of = metrics.character_widths
            wide = {g.code: of.get(g.ch, of["default"]) for g in page.glyphs if g.font_resource.strip("/") == name.strip("/")
                    and g.op.stream == ()}
            font[NameObject("/FirstChar")] = NumberObject(0)
            font[NameObject("/Widths")] = ArrayObject(NumberObject(wide.get(code, 500)) for code in range(256))
            given.append(font)
        real = read_page(doc, pdf_page, page.page) if given else None
    finally:                                       # the file itself is not changed
        for font in given:
            del font["/FirstChar"], font["/Widths"]
    return real if real and [g.code for g in real.glyphs] == [g.code for g in page.glyphs] else None


def look(page: PageContent, pdf_page, doc, box, readings=(), answers=None, added=(), style: str = "teacher") -> dict:
    """For the person who drew the box. readings, answers and added: everything on this page that has words, or
    could. Nothing is changed. "guess" is the app's own reading of these marks, or None; it is never sure."""
    real = _measured(page, pdf_page, doc)
    earlier = _earlier(real, pdf_page, doc, readings, answers, added)
    found = _find(real, pdf_page, doc, box, readings, answers or {}, earlier)
    out = {"kind": found.kind, "bbox": found.bbox, "why": found.why, "taken": found.taken, "replaces": found.replaces,
           "text": "".join(page.glyphs[i].ch or "?" for i in found.glyphs), "guess": None, "parts": [], "whole": None,
           "left": found.left, "holds": _holds(found)}
    if found.kind == "marks":
        out["guess"] = _guess(page, found, readings, style)
        out["parts"] = _parts(real, found.glyphs)
    if not found.why and _is_tagged(page, pdf_page) and found.kind == "drawing":
        out["why"] = _own_tag(page, pdf_page, doc, found)[1]
    if len(found.cut) == 1 and found.why in ("part_of_a_picture", "part_of_a_drawing"):
        out["whole"] = _whole(page, real, pdf_page, doc, found.cut[0], readings, answers or {}, earlier)
    return out


def _whole(page, real, pdf_page, doc, cut, readings, answers: dict, earlier: list) -> list[float] | None:
    """The box around all of a drawing the person boxed a part of, when all of it can have words; else None. Never a
    box that takes something else too, or one side of a shape drawn side by side."""
    op, box = cut
    every = _find(real, pdf_page, doc, box, readings, answers, earlier)
    if every.kind != "drawing" or every.why or every.taken:
        return None
    lines = _all_lines(real)
    if {k for k, _ in every.groups} | {lines[k].op.index for k in every.lines} != {op}:
        return None
    if not every.groups and any(ln.visible and ln.op != OpRef((), op) and _meets(_grown(ln.bbox), box) and not _inside(box, ln.bbox)
                                for ln in lines + real.pieces):
        return None
    if _is_tagged(page, pdf_page) and _own_tag(page, pdf_page, doc, every)[1]:
        return None
    return [round(v, 3) for v in box]


_WORD = re.compile(r"[^\W\d_]{3,}|\b(?:is|of|to|in|or|at|by|if|as|an|on|it|be|do|we|no|so)\b", re.I)
_MATH_WORD = re.compile(r"(?:arc)?(?:sin|cos|tan|cot|sec|csc)h?|log|exp|lim|max|min|mod|gcd|lcm", re.I)


def _parts(page: PageContent, glyphs: list[int]) -> list[dict]:
    """The words of what was picked, each with its box, when some of them are plain English: what a person types stands
    in for ALL of these marks, so they should pick only the math. [] when there is nothing but math."""
    runs: list[list] = []
    for i in glyphs:
        g = page.glyphs[i]
        last = runs[-1][-1] if runs else None
        if last and g.i == last.i + 1 and _gap(last.bbox, g.bbox) < 0.25 * g.size:
            runs[-1].append(g)
        else:
            runs.append([g])
    parts = [("".join(g.ch or "?" for g in run), run) for run in runs]
    if not any(not _MATH_WORD.fullmatch(w) for text, _ in parts for w in _WORD.findall(text)):
        return []
    return [{"text": text, "bbox": [round(v, 3) for v in _around([g.bbox for g in run])]} for text, run in parts]


def _gap(a, b) -> float:
    """How far apart two marks are, whichever way the line runs; below 0 when they overlap."""
    return max(max(a[0], b[0]) - min(a[2], b[2]), max(a[1], b[1]) - min(a[3], b[3]))


def _holds(found: Found) -> dict:
    return {"glyphs": sorted(found.glyphs), "lines": sorted(found.lines), "groups": sorted(op for op, _ in found.groups)}


def _earlier(page, pdf_page, doc, readings, answers, added) -> list[tuple[dict, Found]]:
    out: list[tuple[dict, Found]] = []
    for piece in added:
        out.append((piece, _find(page, pdf_page, doc, piece["box"], readings, answers or {}, out, piece.get("holds"))))
    return out


def _find(page: PageContent, pdf_page, doc, box, readings, answers: dict, earlier: list, holds: dict | None = None) -> Found:
    found = Found()
    if page.broken:
        found.why = "page_commands_broken"
        return found
    box = (min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3]))
    glyph_of, line_of, group_of, worded = _owned(readings, answers, earlier)

    def takes(ids) -> None:
        found.taken += [{"id": i, "words": worded[i]} for i in dict.fromkeys(ids) if i not in [t["id"] for t in found.taken]]

    here = [g for g in page.glyphs if _middle_in(g.bbox, box) and (g.ch is None or g.ch.strip())]
    seen = [g for g in here if g.visible]
    use = [g for g in seen if g.op.stream == ()] or ([] if seen else [g for g in here if g.op.stream == ()])
    picked = use
    use, left = ([g for g in use if g.i in holds["glyphs"]], []) if holds else _without_cut_words(page, use)
    takes(glyph_of[g.i] for g in use if g.i in glyph_of)
    free = [g for g in use if g.i not in glyph_of]
    tagged = _is_tagged(page, pdf_page)
    inside, straddles = _drawn_in(page, box, line_of, small_only=bool(free))
    groups, cut = ([], []) if tagged and free else _groups_in(page, pdf_page, doc, box)
    grouped = {name for name, *_ in groups}
    every = _all_lines(page)
    takes(line_of[k] for k in line_of if k < len(every) and every[k].visible and _inside(every[k].bbox, box)
          and (not holds or k in holds["lines"]))
    if holds:
        inside = [k for k in inside if k in holds["lines"]]
        groups = [g for g in groups if g[1] in holds["groups"]]
    takes(group_of[op] for _name, op, _b in groups if op in group_of)
    groups = [g for g in groups if g[1] not in group_of]
    stuck = [g for g in seen if g.op.stream != () and g.op.stream[0] not in grouped]
    mine = {g.i for g in free}
    held = mine | {i for _piece, got in earlier for i in got.glyphs}
    found.replaces = [r["id"] for r in readings if r["id"] not in worded
                      and {g["i"] for g in r["glyphs"]} & mine and {g["i"] for g in r["glyphs"]} <= held]
    if any(g.i in glyph_of for g in seen if g.op.stream != ()):     # the app already reads math in that group
        groups, stuck = [], stuck or [g for g in seen if g.op.stream != ()]
        takes(glyph_of[g.i] for g in stuck if g.i in glyph_of)
    found.glyphs = [g.i for g in free]
    found.lines = inside
    found.groups = [(op, b) for _name, op, b in groups]
    if free:
        found.kind = "marks" if free[0].visible else "hidden"
    elif found.lines or found.groups:
        found.kind = "drawing"
    if found.kind != "nothing":
        found.bbox = _bbox(page, found)
    if len(use) < len(picked) and found.glyphs:
        found.left = left
    if found.kind == "nothing" or stuck:
        found.cut = cut or straddles
        found.why = ("already_read" if found.taken else "inside_form_xobject" if stuck
                     else "part_of_a_picture" if cut else "part_of_a_drawing" if straddles else "nothing_here")
    elif holds and _holds(found) != {k: sorted(v) for k, v in holds.items()}:
        found.why = "already_read" if found.taken else "nothing_here"       # some of its marks have other words now
    elif _decoration(page, pdf_page, doc) & ({page.glyphs[i].op.index for i in found.glyphs} | {op for op, _ in found.groups}
                                             | {every[k].op.index for k in found.lines}):
        found.why = "math_marked_as_decoration"
    return found


def _decoration(page: PageContent, pdf_page, doc) -> frozenset[int]:
    """The page's own commands inside an /Artifact: the file says to skip them, so they never get a tag."""
    if "added_decoration" not in page.__dict__:
        content = ContentStream(pdf_page.get_contents(), doc) if pdf_page.get_contents() is not None else None
        ops = content.operations if content is not None and b"/Artifact" in content.get_data() else []
        page.__dict__["added_decoration"] = frozenset(k for k, flag in enumerate(artifact_flags(ops)) if flag)
    return page.__dict__["added_decoration"]


_PLAIN = re.compile(r"[A-Za-z][a-z]{2,}")
_CLOSE = 0.1           # em: letters of one word are nearer than this; a thin space (0.17) already parts "sin x"


def _without_cut_words(page: PageContent, picked: list) -> tuple[list, list[str]]:
    """A box drawn by hand around "3k" often touches the l of "long" next to it. When a box has only the first or last
    letters of a plain word, half of it or less, they stay with their word, unless they are all there is. Letters that
    belong to the math (2sin x, lwh + 3, 3abc) are kept: when in doubt, the box is right. Also the words left out."""
    glyphs, mine = page.glyphs, {g.i for g in picked}

    def letter(g) -> bool:
        return bool(g.ch and g.ch.isascii() and g.ch.isalpha() and g.visible and not g.math_letter)

    def close(a, b) -> bool:
        return a.op.stream == b.op.stream and _gap(a.bbox, b.bbox) < _CLOSE * a.size

    def joined(a, b) -> bool:
        m = a.matrix
        off = abs((b.origin[0] - a.origin[0]) * m[1] - (b.origin[1] - a.origin[1]) * m[0]) / ((m[0] ** 2 + m[1] ** 2) ** 0.5 or 1)
        return letter(b) and close(a, b) and off < 0.05 * a.size and abs(a.size - b.size) < 0.05 * a.size

    def held(at: int, step: int) -> bool:
        """Is the picked mark next to this end of the word math the letters go with: against it, or an operator?"""
        end, k = glyphs[at], at + step
        while 0 <= k < len(glyphs) and glyphs[k].ch is not None and not glyphs[k].ch.strip():
            k += step
        if not 0 <= k < len(glyphs) or k not in mine:
            return False
        ch = glyphs[k].ch
        return close(end, glyphs[k]) or ch is None or not (ch.isalnum() or ch in ".,;:!?()[]'\"\u2019\u201c\u201d")

    drop: set[int] = set()
    left: list[str] = []
    for g in picked:
        if not letter(g) or g.i in drop:
            continue
        first = last = g.i
        while first > 0 and joined(glyphs[first], glyphs[first - 1]):
            first -= 1
        while last + 1 < len(glyphs) and joined(glyphs[last], glyphs[last + 1]):
            last += 1
        word, text = range(first, last + 1), "".join(glyphs[k].ch for k in range(first, last + 1))
        inside = sorted(mine & set(word))
        if not _PLAIN.fullmatch(text) or not re.search("[aeiou]", text, re.I) or _MATH_WORD.match(text) or 2 * len(inside) > len(word):
            continue
        starts, ends = inside == list(word[:len(inside)]), inside == list(word[-len(inside):])
        if starts and not held(first, -1) or ends and not held(last, 1):
            drop |= set(inside)
            left.append(text)
    kept = [g for g in picked if g.i not in drop]
    return (kept, left) if kept else (picked, [])


def _owned(readings, answers: dict, earlier: list) -> tuple[dict, dict, dict, dict]:
    """Which piece with words holds each glyph, each drawn line and each picture or drawn group, and those words."""
    from .fix import _bar_lines                 # fix.py imports this file, so this waits until it is asked
    glyph_of, line_of, group_of, worded = {}, {}, {}, {}
    for r in readings:
        words = answers.get(r["id"]) or (r["speech"] if r["status"] == "ok" else None)
        if words:
            worded[r["id"]] = words
            glyph_of.update((g["i"], r["id"]) for g in r["glyphs"])
            line_of.update((k, r["id"]) for k in _bar_lines(r["tree"]))
    for piece, got in earlier:
        worded[piece["id"]] = piece["words"]
        glyph_of.update((i, piece["id"]) for i in got.glyphs)
        line_of.update((k, piece["id"]) for k in got.lines)
        group_of.update((op, piece["id"]) for op, _ in got.groups)
    return glyph_of, line_of, group_of, worded


def _bbox(page: PageContent, found: Found) -> list[float]:
    """Tight around everything found, in this page's own measure (see _measured)."""
    boxes = [page.glyphs[i].bbox for i in found.glyphs] + [_all_lines(page)[k].bbox for k in found.lines]
    return [round(v, 3) for v in _around(boxes + [b for _, b in found.groups])]


def _middle_in(b, box) -> bool:
    return box[0] <= (b[0] + b[2]) / 2 <= box[2] and box[1] <= (b[1] + b[3]) / 2 <= box[3]


def _inside(b, box) -> bool:
    return b[0] >= box[0] - SLOP and b[1] >= box[1] - SLOP and b[2] <= box[2] + SLOP and b[3] <= box[3] + SLOP


def _meets(b, box) -> bool:
    return b[0] < box[2] and b[2] > box[0] and b[1] < box[3] and b[3] > box[1]


def _grown(b) -> tuple:
    return (b[0] - SLOP, b[1] - SLOP, b[2] + SLOP, b[3] + SLOP)


def _all_lines(page: PageContent) -> list[Line]:
    return page.lines + page.drawn


def _drawn_in(page: PageContent, box, line_of: dict, small_only: bool) -> tuple[list[int], list[tuple]]:
    """Painted lines and shapes that lie wholly in the box, as places in _all_lines(), and (operator, box) of those that
    lie partly in it. One painting command can draw several shapes; it counts only when all of them are inside."""
    every = _all_lines(page)
    outside = {ln.op for ln in every + page.pieces if ln.visible and not _inside(ln.bbox, box)}
    outside |= {every[k].op for k in line_of if k < len(every)}
    inside, partly = [], {}
    for k, ln in enumerate(every):
        if not ln.visible or ln.op.stream != () or k in line_of:
            continue
        if small_only and k >= len(page.lines):
            break
        if ln.op not in outside:
            inside.append(k)
        elif _meets(ln.bbox, box):
            partly[ln.op.index] = _around([m.bbox for m in every + page.pieces if m.visible and m.op == ln.op])
    return inside, list(partly.items())


def _groups_in(page: PageContent, pdf_page, doc, box) -> tuple[list[tuple], list[tuple]]:
    """Whole pictures and drawn groups (Do, inline pictures) in the box: (name, operator, box); and (operator,
    box) of those it covers only a part of."""
    if not page.images and not page.forms:
        return [], []
    out, cut = [], []
    placed = _placed_groups(pdf_page, doc)
    names = [name for name, *_ in placed]
    for name, op, b, own_tags in placed:
        marks = [m.bbox for m in _all_lines(page) + page.images if m.op.stream[:1] == (name,)] + \
                [g.bbox for g in page.glyphs if g.visible and g.op.stream[:1] == (name,)]
        once = bool(marks) and names.count(name) == 1                     # then the marks are all its own
        whole = _inside(b, box) or once and all(_inside(m, box) for m in marks)
        if whole and not own_tags:
            out.append((name, op, b if _inside(b, box) else _around(marks)))
        elif _meets(b, box) and (whole or not marks or any(_meets(m, box) for m in marks)):
            cut.append((op, _around(marks) if once else b))
    return out, cut


def _around(boxes) -> tuple:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _placed_groups(pdf_page, doc) -> list[tuple]:
    """Every picture or drawn group the page's own content draws: (name, operator, box, does it hold tags of its own)."""
    resources = pdf_page.get("/Resources")
    xobjects = resources.get_object().get("/XObject") if resources is not None else None
    xobjects = xobjects.get_object() if xobjects is not None else {}
    out, ctm, stack = [], IDENTITY, []
    for index, (operands, op) in enumerate(ContentStream(pdf_page.get_contents(), doc).operations):
        if op == b"q":
            stack.append(ctm)
        elif op == b"Q" and stack:
            ctm = stack.pop()
        elif op == b"cm":
            ctm = mul(tuple(float(v) for v in operands), ctm)
        elif op == b"INLINE IMAGE":
            out.append(("", index, _corners(ctm, (0, 0, 1, 1)), False))
        elif op == b"Do" and operands[0] in xobjects:
            drawn = xobjects[operands[0]].get_object()
            if drawn.get("/Subtype") == "/Image":
                out.append((str(operands[0]), index, _corners(ctm, (0, 0, 1, 1)), False))
            elif drawn.get("/Subtype") == "/Form" and "/BBox" in drawn:
                at = mul(tuple(float(v) for v in drawn.get("/Matrix", IDENTITY)), ctm)
                tags = "/StructParents" in drawn or "/StructParent" in drawn or b"/MCID" in drawn.get_data()
                out.append((str(operands[0]), index, _corners(at, [float(v) for v in drawn["/BBox"]]), tags))
    return out


def _corners(m, b) -> tuple:
    points = [apply(m, x, y) for x in (b[0], b[2]) for y in (b[1], b[3])]
    return _around([(x, y, x, y) for x, y in points])


def _is_tagged(page: PageContent, pdf_page) -> bool:
    return "/StructParents" in pdf_page or any(g.mcid is not None for g in page.glyphs)


def _guess(page: PageContent, found: Found, readings, style: str) -> str | None:
    """The app's own reading of exactly these marks. It may be wrong: a person says yes before it is used."""
    ids = set(found.glyphs)
    for r in readings:
        if r["id"] in found.replaces and r.get("speech") and {g["i"] for g in r["glyphs"]} == ids:
            return r["speech"]
    try:
        pm = PageMath(page)
        if any(pm.is_word_letter(i) for i in ids):
            return None                                  # plain words: nothing to guess, the person knows them
        bars = sorted(k for k in found.lines if k in pm.bars)
        roots = [r for r in pm.root_seeds() if r[0] in ids]
        tree = RegionParser(pm).parse(sorted(ids), bars, roots)
        speech = check(page, sorted(ids), bars, tree, Box(*_bbox(page, found)), style).speech
    except Exception:  # noqa: BLE001 (the marks can be anything at all; no guess is a fine answer, the box stays empty)
        return None
    return speech if speech and "\ufffd" not in speech else None


# ------------------------------------------------------------------ writing: called by fix()

def join(added, pages: list, writer, by_page: dict, all_by_page: dict, answers: dict) -> dict:
    """Put each piece into by_page as if the app had read it, after the app's own. Returns what settle() needs."""
    state = {"pieces": {}, "skipped": [], "drawings": [], "retagged": [], "app_pages": set(all_by_page),
             "app_words": set(by_page)}
    order: dict[int, list] = {}
    for piece in added:
        words = " ".join(str(piece["words"]).split())
        if words and 1 <= piece["page"] <= len(pages):
            order.setdefault(piece["page"], []).append({**piece, "words": words})
        else:
            state["skipped"].append({"id": piece["id"], "why": "no words" if not words else "nothing_here"})
    for k, page in enumerate(pages):
        n = page.page
        readings = list(all_by_page.get(n, []))
        earlier: list = []
        pdf_page = writer.pages[n - 1]
        for piece in order.get(n, []):
            found = _find(_measured(page, pdf_page, writer), pdf_page, writer, piece["box"], readings, answers, earlier, piece.get("holds"))
            tag, why = None, found.why
            if not why and found.kind == "drawing" and _is_tagged(page, pdf_page):
                tag, why = _own_tag(page, pdf_page, writer, found)       # now, while the page is as it was read
            if why:
                state["skipped"].append({"id": piece["id"], "why": why})
                continue
            earlier.append((piece, found))
            state["pieces"][piece["id"]] = n
            if tag is not None:
                state["drawings"].append((piece, tag))
                continue
            pages[k], lines = _with_groups(page, pages[k], found)
            reading = _reading(page, piece, found, lines)
            by_page.setdefault(n, []).append(reading)
            all_by_page.setdefault(n, []).append(reading)
    return state


def _with_groups(page: PageContent, grown: PageContent, found: Found) -> tuple[PageContent, list[int]]:
    """fix() wraps a drawn line by its place in page.lines. Bigger drawings and pictures get a place there too, in a
    copy (grown): the page itself is kept for the next read."""
    lines, every, out = list(grown.lines), _all_lines(page), []
    for k in found.lines:
        if k < len(page.lines):
            out.append(k)
        else:
            out.append(len(lines))
            lines.append(every[k])
    for op, box in found.groups:
        out.append(len(lines))
        lines.append(Line(kind="picture", bbox=box, thickness=0.0, points=(), op=OpRef((), op), start=op, visible=True))
    return replace(grown, lines=lines), out


def _reading(page: PageContent, piece: dict, found: Found, lines: list[int]) -> dict:
    return {"id": piece["id"], "page": page.page, "bbox": _bbox(page, found), "status": "ok", "why": None, "added": True,
            "glyphs": [page.glyphs[i].to_contract() for i in found.glyphs], "speech": piece["words"], "alt": piece["words"],
            "tree": {"t": "row", "c": [{"t": "text", "v": "", "g": [], "line": k} for k in lines]}}


def in_order(page: PageContent, plan, readings: list[dict]) -> None:
    """On a page without tags a drawing would be read where the file draws it, often after all the text. Read it after
    the text beside or above it instead. plan: the PagePlan fix() made, changed here."""
    hosted = {f for fs in plan.after.values() for f in fs}
    mine = [f for f, r in enumerate(readings) if r.get("added") and not r["glyphs"] and f not in hosted]
    for f in sorted(mine, key=lambda f: (-readings[f]["bbox"][3], readings[f]["bbox"][0])):
        host = _text_before(page, plan.owners, readings[f]["bbox"])
        if host is not None:
            plan.after.setdefault(host, []).append(f)


def _text_before(page: PageContent, owners: dict, box) -> int | None:
    """The last letter of the line of text nearest to a drawing, beside it on the left or above it; when there is none,
    of the first line below it. None leaves the drawing where the file draws it."""
    words = [g for g in page.glyphs if g.i not in owners and g.op.stream == () and g.visible and g.ch and g.ch.strip()]

    def far(g) -> float | None:
        b, middle = g.bbox, (g.bbox[1] + g.bbox[3]) / 2
        if middle > box[3]:
            return max(b[1] - box[3], 0) + max(b[0] - box[2], box[0] - b[2], 0)
        return box[0] - b[2] if middle > box[1] and b[2] <= box[0] + SLOP else None

    before = [(far(g), g) for g in words if far(g) is not None]
    if before:
        near = min(before, key=lambda pair: pair[0])[1]
    elif words:
        near = max(words, key=lambda g: g.bbox[3])
    else:
        return None
    line = [g for g in words if g.op == near.op or abs(g.bbox[1] - near.bbox[1]) < 0.3 * near.size]
    if len({round(g.bbox[0]) for g in line}) < len({round(g.bbox[1]) for g in line}):
        return None                                                   # the text runs up the page: up is not "before"
    end = near
    row = sorted(line, key=lambda g: g.bbox[0])
    for k, g in enumerate(row):
        # After "10." or "Step 1:" there is more room before its words. After "Shape 1" the next words may stand over the next drawing.
        label = _run_up_to(row, end)
        words_after = k and row[k - 1] is end and _LABEL.fullmatch(label) and (g.bbox[0] < box[2] or _starts_words(label, _run_from(row, g)))
        room = 3 if g.op == end.op or words_after else 1.2
        if 0 <= g.bbox[0] - end.bbox[0] and g.bbox[0] - end.bbox[2] < room * near.size:
            end = g
    return end.i


_LABEL = re.compile(r"\(?([A-Za-z\u2022]|[A-Za-z]{0,9}\d{1,3}[a-z]?)[.):]*")      # "A", "10.", "(b)", "Q12.", "Step 1:", "Example 1"


_BEFORE_WORDS = re.compile(r"\(?([A-Za-z]|[A-Za-z]{0,9}\d{1,3}[a-z]?)[.):]+|(?i:step|example|problem|question|exercise|task|activity)\d{1,3}[a-z]?")
_NEXT_LABEL = re.compile(r"\(?(\d{1,3}[a-z]?|[A-Za-z])[.)](?!\d)")


def _starts_words(label: str, after: str) -> bool:
    """Does the text after a label and some room belong to it: "Step 1:" then "Fold the paper", not "Step 2: Cut"?"""
    if not _BEFORE_WORDS.fullmatch(label) or _LABEL.fullmatch(after) or _NEXT_LABEL.match(after):
        return False
    word = re.match(r"[A-Za-z]{2,}(?=\d)", label)
    return not (word and re.match(re.escape(word[0]) + r"\d", after))


def _run_up_to(row: list, end) -> str:
    """What the line says from its start, or from the last wide gap, up to one mark; row goes from left to right."""
    text, last = "", None
    for g in row:
        if last is not None and g.bbox[0] - last.bbox[2] >= 3 * end.size:
            text = ""
        text, last = text + g.ch, g
        if g is end:
            break
    return text


def _run_from(row: list, start) -> str:
    """What the line says from one mark on, up to the next gap that is wider than the room between words."""
    text, last = "", None
    for g in row:
        if last is None and g is not start:
            continue
        if last is not None and g.bbox[0] - last.bbox[2] >= 1.2 * start.size:
            break
        text, last = text + g.ch, g
    return text


NO_PLAN = (CannotSplit, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError)   # as in fix.py


def fitting(plan, readings: list[dict], every: list[dict], state: dict | None) -> tuple[list[dict], list[dict]]:
    """On a page that already has tags one piece that cannot be cut out stops every other piece in the same tag. So
    each added piece is tried with the app's own, and left out when it would cost one of them its place."""
    mine = [r for r in readings if r.get("added")]
    if not mine:
        return readings, every

    def tried(extra):
        try:
            why, active, *_ = plan([r for r in readings if not r.get("added")] + extra,
                                   [r for r in every if not r.get("added")] + extra)
            return {r["id"] for r in active.values()}, why
        except NO_PLAN:
            return set(), {}

    kept: list[dict] = []
    placed, _ = tried(kept)
    for r in mine:
        got, why = tried(kept + [r])
        if placed | {r["id"]} <= got:
            kept.append(r)
            placed = got
        else:
            state["skipped"].append({"id": r["id"], "why": why.get(r["id"]) or "would_push_out_another_piece"})
    out = {r["id"] for r in mine} - {r["id"] for r in kept}
    return [r for r in readings if r["id"] not in out], [r for r in every if r["id"] not in out]


def _own_tag(page: PageContent, pdf_page, doc, found: Found):
    """A drawing on a page with tags: (the tag that holds it and nothing else, None), or (None, why not)."""
    try:
        return _own_tag_of(page, pdf_page, doc, found)
    except NO_PLAN:
        return None, "tags_do_not_match"


def _own_tag_of(page: PageContent, pdf_page, doc, found: Found):
    ops = list(ContentStream(pdf_page.get_contents(), doc).operations)
    marked = scan_marked(ops)
    chosen = {op for op, _ in found.groups} | {_all_lines(page)[k].op.index for k in found.lines}
    pieces = {marked.piece_of[k] for k in chosen}
    if -1 in pieces:
        return None, "math_outside_every_tag"
    root = document_root(doc).get("/StructTreeRoot")
    key = pdf_page.get("/StructParents")
    if root is None or key is None:
        return None, "page_has_no_tag_list"
    if sum(p.get("/StructParents") == key for p in doc.pages) != 1:
        return None, "two_pages_share_a_tag_list"
    root = root.get_object()
    parents = _number_tree_get(root["/ParentTree"].get_object(), int(key), 0).get_object()
    mcids = set()
    for n in pieces:
        piece = marked.pieces[n]
        if piece.nested or piece.end < 0 or piece.mcid is None or piece.mcid in marked.repeated:
            return None, "tags_do_not_match"
        mcids.add(piece.mcid)
        drawn = {k for k in range(piece.start, piece.end) if ops[k][1] in PAINT + OTHER_DRAWS + SHOW_OPS
                 and ops[k][1] != b"n"}
        if not drawn <= chosen:
            return None, "part_of_a_drawing"
    tags = {parents[m].idnum: parents[m] for m in mcids}
    if len(tags) != 1:
        return None, "math_crosses_two_tags"
    (ref,) = tags.values()
    tag = ref.get_object()
    if [_mcid_of(kid, tag.get("/Pg"), pdf_page.indirect_reference) for kid in _kid_list(tag)] != sorted(mcids):
        return None, "part_of_a_drawing"
    if _role(tag, root) not in OWN_TAG:
        return None, "tag_kind_not_known"
    if _says_something(tag):
        return None, "tag_has_its_own_words"
    return tag, None


def _role(tag, root) -> str:
    if "/NS" in tag:
        return ""
    name, roles = str(tag.get("/S", "")), root.get("/RoleMap")
    roles = roles.get_object() if roles is not None else {}
    for _ in range(10):
        if name not in roles:
            break
        name = str(roles[name])
    return name


def _says_something(tag) -> bool:
    for _ in range(64):
        if tag is None:
            return False
        tag = tag.get_object()
        if any(str(tag.get(k, "") or "").strip() for k in ("/Alt", "/ActualText")) or tag.get("/S") == "/Formula":
            return True
        tag = tag.get("/P")
    return True


def on_drawings(state: dict, editor) -> None:
    """A picture that has a tag of its own, with no words: the tag becomes a Formula that says the person's words.
    Nothing on the page itself is touched."""
    for piece, tag in state["drawings"]:
        tag[NameObject("/S")] = NameObject("/Formula")
        tag[NameObject("/Alt")] = TextStringObject(piece["words"])
        made = for_tag({"added": True}, piece["words"])
        if made:
            editor.attach_mathml(tag, made)
        state["retagged"].append(piece["id"])


def settle(report: dict, state: dict) -> None:
    """Take the added pieces out of the app's own counts and list them apart: added_written and added_skipped."""
    pieces = state["pieces"]
    written = [i for i in report["formulas_written"] if i in pieces] + state["retagged"]
    skipped = {s["id"]: s["why"] for s in state["skipped"]}
    for s in report["formulas_skipped"]:
        if s["id"] in pieces:
            skipped.setdefault(s["id"], s.get("tag_why") or s["why"])
    for i in pieces:                               # its marks were found, and then nothing on the page took a tag
        if i not in written:
            skipped.setdefault(i, "math_marked_as_decoration")
    report["formulas_written"] = [i for i in report["formulas_written"] if i not in pieces]
    report["formulas_skipped"] = [s for s in report["formulas_skipped"] if s["id"] not in pieces]
    for row in report["pages_not_fixed"]:
        row["formulas"] = [i for i in row["formulas"] if i not in pieces]
    for row in report["pages_tagged"]:
        row["formulas"] -= sum(pieces[i] == row["page"] for i in written)
    for row in report["pages_written_into_tags"]:
        n = row["page"]
        row["written"] -= sum(at == n and i in written and i not in state["retagged"] for i, at in pieces.items())
        left_as_is = n in state["app_words"] and not row["written"]
        report["pages_already_tagged"] = [k for k in report["pages_already_tagged"] if k != n] + [n] * left_as_is
    report["pages_written_into_tags"] = [r for r in report["pages_written_into_tags"] if r["page"] in state["app_pages"]]
    report["added_written"] = [i for i in pieces if i in written]
    report["added_skipped"] = [{"id": i, "why": why} for i, why in skipped.items()]


# ------------------------------------------------------------------ the shortcuts beside the words box

_PART = re.compile(r"\d[\d,]*(?:\.\d+)?|\.\d+|[A-Za-z]|[-+\u2212\u00d7\u00f7*=<>()\u2264\u2265.%$\u00b0]")


def phrase(kind: str, parts: list[str], style: str = "teacher") -> str:
    """A fraction, power, root or mixed number typed as its parts, in the wording the app itself uses (engine/speech.py).
    "" when a part is empty or holds something I have no words for: the person then types the words."""
    try:
        got = [_part(p) for p in parts]
        if kind == "fraction":
            tree = {"t": "frac", "n": got[0], "d": got[1], "bar": []}
        elif kind == "power":
            tree = {"t": "sup", "b": got[0], "e": got[1]}
        elif kind == "root":
            tree = {"t": "root", "c": got[0], "i": None}
        elif kind == "mixed" and all(g["t"] == "num" for g in got):
            tree = {"t": "mixed", "w": got[0], "f": {"t": "frac", "n": got[1], "d": got[2], "bar": []}}
        else:
            return ""
        return to_speech(tree, style)
    except (ValueError, KeyError, IndexError):
        return ""


def _part(text: str) -> dict:
    left = _PART.sub("", text).strip()
    marks = _PART.findall(text)
    if left or not marks:
        raise ValueError(text)
    same = {"-": "\u2212", "*": "\u00d7"}
    return row([leaf("num", m.replace(",", ""), []) if m[0].isdigit() or len(m) > 1 else
                leaf("id", m, []) if m.isalpha() else leaf("op", same.get(m, m), []) for m in marks])
