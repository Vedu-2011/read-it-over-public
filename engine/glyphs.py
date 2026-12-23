"""Glyph reader: walk a page's content stream (and the Form XObjects it draws) and return every glyph
with its text, box, size, font, matrix and the exact show-operator that drew it, plus thin bars and
small line paths that could be fraction bars or root signs.

Coordinates are PDF points in the page's default user space (origin bottom-left).
Pure Python on top of pypdf, so it runs in the browser through Pyodide.
"""
from __future__ import annotations

import io
import math
from dataclasses import asdict, dataclass, field

from pypdf import PdfReader
from pypdf.generic import ContentStream, DictionaryObject, NameObject

from .fonts import Font, load_font

Matrix = tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

THIN_MAX = 2.0          # a bar is at most this thick (points)
BAR_MIN_LENGTH = 3.0    # and at least this long
SMALL_PATH_MAX = 120.0  # stroked polylines this small may be root signs
COVER_MIN = 1.0         # a shape thinner than this (points) cannot hide a glyph
FAINT = 0.05            # paint fainter than this cannot be seen (hidden machine-read text uses 0)
MAX_FORM_DEPTH = 8
# Operand counts fixed by the PDF spec (ISO 32000-1, Annex A). A different count means a broken command.
ARITY = {b"q": 0, b"Q": 0, b"cm": 6, b"gs": 1, b"w": 1, b"J": 1, b"j": 1, b"M": 1, b"d": 2, b"ri": 1, b"i": 1,
         b"cs": 1, b"CS": 1, b"g": 1, b"G": 1, b"rg": 3, b"RG": 3, b"k": 4, b"K": 4,
         b"BMC": 1, b"BDC": 2, b"EMC": 0, b"MP": 1, b"DP": 2,
         b"BT": 0, b"ET": 0, b"Tf": 2, b"Tc": 1, b"Tw": 1, b"Tz": 1, b"TL": 1, b"Ts": 1, b"Tr": 1,
         b"Td": 2, b"TD": 2, b"Tm": 6, b"T*": 0, b"Tj": 1, b"'": 1, b'"': 3, b"TJ": 1,
         b"m": 2, b"l": 2, b"c": 6, b"v": 4, b"y": 4, b"re": 4, b"h": 0,
         b"S": 0, b"s": 0, b"f": 0, b"F": 0, b"f*": 0, b"B": 0, b"B*": 0, b"b": 0, b"b*": 0, b"n": 0,
         b"W": 0, b"W*": 0, b"Do": 1, b"sh": 1, b"d0": 2, b"d1": 6, b"BX": 0, b"EX": 0}


def mul(m1: Matrix, m2: Matrix) -> Matrix:
    """m1 applied first, then m2 (PDF row-vector convention)."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + b1 * c2, a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2, e1 * b2 + f1 * d2 + f2,
    )


def apply(m: Matrix, x: float, y: float) -> tuple[float, float]:
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def _bbox(points) -> tuple[float, float, float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


@dataclass(frozen=True)
class OpRef:
    """Where something sits in the content: which stream, which operator, which piece of it."""
    stream: tuple[str, ...]  # () = the page's own content; ("/Fm0",) = inside Form XObject /Fm0
    index: int               # position in pypdf ContentStream(...).operations of that stream
    item: int = 0            # element of a TJ array (0 for Tj, ', ")
    char: int = 0            # glyph number inside that string
    code_bytes: int = 1      # bytes per character code in that string (2 for Identity-H fonts)


@dataclass(frozen=True)
class Glyph:
    i: int
    ch: str | None
    code: int
    bbox: tuple[float, float, float, float]
    size: float
    font: str
    font_resource: str
    matrix: Matrix
    origin: tuple[float, float]
    advance: float
    op: OpRef
    mcid: int | None
    visible: bool
    tight: bool = False   # True when bbox is the real ink box (Type3 d1); else ascent/descent box

    def to_contract(self) -> dict:
        return {"i": self.i, "ch": self.ch, "bbox": [round(v, 3) for v in self.bbox],
                "size": round(self.size, 3), "font": self.font}


@dataclass(frozen=True)
class Line:
    kind: str          # "hbar" (thin, horizontal), "vbar", "bar" (thin, slanted), "path" (small stroked polyline),
                       # "shape" (any other small painted area, such as a \u03c0 drawn as an outline)
    bbox: tuple[float, float, float, float]
    thickness: float
    points: tuple[tuple[float, float], ...]
    op: OpRef          # the painting operator (f, S, ...)
    start: int         # index of the first path-building operator
    visible: bool


@dataclass(frozen=True)
class Image:
    bbox: tuple[float, float, float, float]
    op: OpRef


@dataclass
class PageContent:
    page: int                      # 1-based
    mediabox: tuple[float, float, float, float]
    glyphs: list[Glyph] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    images: list[Image] = field(default_factory=list)
    forms: dict[tuple[str, ...], object] = field(default_factory=dict)  # stream path -> indirect ref of the form
    drawn: list[Line] = field(default_factory=list)  # bigger painted paths (kind "big"): grids, boxes, graph axes
    broken: int = 0                # drawing commands skipped because they were malformed; > 0 means do not trust the page
    covered: set[int] = field(default_factory=set)   # glyphs with a filled shape or picture painted over their middle

    def text(self) -> str:
        return "".join(g.ch if g.ch is not None else "\ufffd" for g in self.glyphs)

    def to_dict(self) -> dict:
        return {
            "page": self.page,
            "mediabox": list(self.mediabox),
            "glyphs": [asdict(g) for g in self.glyphs],
            "lines": [asdict(ln) for ln in self.lines],
            "images": [asdict(im) for im in self.images],
        }


@dataclass
class _GState:
    ctm: Matrix = IDENTITY
    line_width: float = 1.0
    font: Font | None = None
    font_size: float = 0.0
    char_space: float = 0.0
    word_space: float = 0.0
    h_scale: float = 1.0
    leading: float = 0.0
    rise: float = 0.0
    render_mode: int = 0
    fill_white: bool = False
    stroke_white: bool = False
    fill_cs: str = "DeviceGray"
    stroke_cs: str = "DeviceGray"
    fill_alpha: float = 1.0
    stroke_alpha: float = 1.0
    clip: tuple[float, float, float, float] | None = None   # box around the clipping path; nothing outside it shows

    def copy(self) -> "_GState":
        return _GState(**self.__dict__)


def _num(v) -> float:
    x = float(v)
    if not math.isfinite(x):
        raise ValueError("not a finite number")
    return x


def _string_bytes(s) -> bytes:
    if isinstance(s, bytes):
        return bytes(s)
    original = getattr(s, "original_bytes", None)
    if original is not None:
        return bytes(original)
    return str(s).encode("latin-1", errors="replace")


_CS_FOR_OP = {b"g": "DeviceGray", b"G": "DeviceGray", b"rg": "DeviceRGB", b"RG": "DeviceRGB",
              b"k": "DeviceCMYK", b"K": "DeviceCMYK"}


def _colorspace_kind(name, resources) -> str:
    """DeviceGray / DeviceRGB / DeviceCMYK / Separation / DeviceN / Pattern / Indexed / Other."""
    name_str = str(name)[1:] if str(name).startswith("/") else str(name)
    if name_str in ("DeviceGray", "DeviceRGB", "DeviceCMYK", "Pattern", "G", "RGB", "CMYK"):
        return {"G": "DeviceGray", "RGB": "DeviceRGB", "CMYK": "DeviceCMYK"}.get(name_str, name_str)
    spaces = resources.get("/ColorSpace") if resources is not None else None
    cs = spaces.get_object().get(name) if spaces is not None else None
    if cs is None:
        return "Other"
    cs = cs.get_object()
    if not isinstance(cs, list):
        return str(cs)[1:]
    family = str(cs[0])[1:]
    if family == "ICCBased":
        n = int(cs[1].get_object().get("/N", 0))
        return {1: "DeviceGray", 3: "DeviceRGB", 4: "DeviceCMYK"}.get(n, "Other")
    if family == "CalGray":
        return "DeviceGray"
    if family in ("CalRGB", "Lab"):
        return "DeviceRGB" if family == "CalRGB" else "Other"
    return family


def _is_white(op: bytes, operands, cs_kind: str = "DeviceGray") -> bool | None:
    try:
        vals = [float(v) for v in operands if not isinstance(v, NameObject)]
    except (TypeError, ValueError):
        return None
    if op in (b"g", b"G"):
        return len(vals) == 1 and vals[0] >= 0.999
    if op in (b"rg", b"RG"):
        return len(vals) == 3 and min(vals) >= 0.999
    if op in (b"k", b"K"):
        return len(vals) == 4 and max(vals) <= 0.001
    if op in (b"sc", b"scn", b"SC", b"SCN"):
        if cs_kind in ("Separation", "DeviceN"):
            return bool(vals) and max(vals) <= 0.001  # tint 0 = no ink
        if cs_kind == "DeviceGray" and len(vals) == 1:
            return vals[0] >= 0.999
        if cs_kind == "DeviceRGB" and len(vals) == 3:
            return min(vals) >= 0.999
        if cs_kind == "DeviceCMYK" and len(vals) == 4:
            return max(vals) <= 0.001
    return None


class _Walker:
    def __init__(self, reader_or_writer, page, page_number: int):
        self.doc = reader_or_writer
        self.page = page
        box = page.mediabox
        self.out = PageContent(page=page_number, mediabox=tuple(float(v) for v in box))
        self.font_cache: dict[int, Font] = {}
        self.glyph_count = 0

    # ------------------------------------------------------------ fonts
    def _font(self, resources, name) -> Font | None:
        fonts = resources.get("/Font") if resources is not None else None
        if fonts is None:
            return None
        fonts = fonts.get_object()
        ref = fonts.get(name)
        if ref is None:
            return None
        key = id(ref.get_object()) if not hasattr(ref, "idnum") else ref.idnum
        if key not in self.font_cache:
            self.font_cache[key] = load_font(str(name), ref.get_object())
        return self.font_cache[key]

    # ------------------------------------------------------------ main walk
    def walk(self, content, resources, stream: tuple[str, ...], gs: _GState, depth: int = 0) -> None:
        if content is None or depth > MAX_FORM_DEPTH:
            return
        try:
            ops = content.operations
        except Exception:  # noqa: BLE001 (pypdf raises many kinds for a stream it cannot parse; all mean the same here)
            self.out.broken += 1              # the drawing commands cannot be parsed at all
            return
        stack: list[_GState] = []
        mc_stack: list[int | None] = []
        tm = tlm = IDENTITY
        path: list[list[tuple[float, float]]] = []
        path_start: int | None = None
        clip_next = False

        def current_mcid() -> int | None:
            for m in reversed(mc_stack):
                if m is not None:
                    return m
            return None

        for index, (operands, op) in enumerate(ops):
            if ARITY.get(op, len(operands)) != len(operands):
                self.out.broken += 1          # wrong number of operands: a viewer guesses, so we do not read the page
                continue
            try:
                # ---- graphics state
                if op == b"q":
                    stack.append(gs.copy())
                elif op == b"Q":
                    if stack:
                        gs = stack.pop()
                elif op == b"cm":
                    gs.ctm = mul(tuple(_num(v) for v in operands), gs.ctm)
                elif op == b"gs":
                    self._ext_gstate(operands[0], resources, gs)
                elif op == b"w":
                    gs.line_width = _num(operands[0])
                elif op == b"cs":
                    gs.fill_cs = _colorspace_kind(operands[0], resources)
                    gs.fill_white = False  # cs resets the colour to its initial value, which is never white
                elif op == b"CS":
                    gs.stroke_cs = _colorspace_kind(operands[0], resources)
                    gs.stroke_white = False
                elif op in (b"g", b"rg", b"k"):
                    gs.fill_cs = _CS_FOR_OP[op]
                    gs.fill_white = bool(_is_white(op, operands))
                elif op in (b"G", b"RG", b"K"):
                    gs.stroke_cs = _CS_FOR_OP[op]
                    gs.stroke_white = bool(_is_white(op, operands))
                elif op in (b"sc", b"scn"):
                    gs.fill_white = bool(_is_white(op, operands, gs.fill_cs))
                elif op in (b"SC", b"SCN"):
                    gs.stroke_white = bool(_is_white(op, operands, gs.stroke_cs))
                # ---- marked content
                elif op == b"BMC":
                    mc_stack.append(None)
                elif op == b"BDC":
                    mc_stack.append(self._mcid(operands, resources))
                elif op == b"EMC":
                    if mc_stack:
                        mc_stack.pop()
                # ---- text state
                elif op == b"BT":
                    tm = tlm = IDENTITY
                elif op == b"Tf":
                    gs.font = self._font(resources, operands[0])
                    gs.font_size = _num(operands[1])
                elif op == b"Tc":
                    gs.char_space = _num(operands[0])
                elif op == b"Tw":
                    gs.word_space = _num(operands[0])
                elif op == b"Tz":
                    gs.h_scale = _num(operands[0]) / 100.0
                elif op == b"TL":
                    gs.leading = _num(operands[0])
                elif op == b"Ts":
                    gs.rise = _num(operands[0])
                elif op == b"Tr":
                    gs.render_mode = int(_num(operands[0]))
                elif op == b"Td":
                    tlm = mul((1, 0, 0, 1, _num(operands[0]), _num(operands[1])), tlm)
                    tm = tlm
                elif op == b"TD":
                    gs.leading = -_num(operands[1])
                    tlm = mul((1, 0, 0, 1, _num(operands[0]), _num(operands[1])), tlm)
                    tm = tlm
                elif op == b"Tm":
                    tm = tlm = tuple(_num(v) for v in operands)
                elif op == b"T*":
                    tlm = mul((1, 0, 0, 1, 0, -gs.leading), tlm)
                    tm = tlm
                # ---- text showing
                elif op == b"Tj":
                    tm = self._show(operands[0], gs, tm, OpRef(stream, index, 0), current_mcid())
                elif op == b"'":
                    tlm = mul((1, 0, 0, 1, 0, -gs.leading), tlm)
                    tm = self._show(operands[0], gs, tlm, OpRef(stream, index, 0), current_mcid())
                elif op == b'"':
                    gs.word_space, gs.char_space = _num(operands[0]), _num(operands[1])
                    tlm = mul((1, 0, 0, 1, 0, -gs.leading), tlm)
                    tm = self._show(operands[2], gs, tlm, OpRef(stream, index, 0), current_mcid())
                elif op == b"TJ":
                    for item, element in enumerate(operands[0]):
                        if isinstance(element, (int, float)) or hasattr(element, "as_numeric"):
                            try:
                                shift = -_num(element) / 1000.0 * gs.font_size * gs.h_scale
                            except (TypeError, ValueError):
                                continue
                            tm = mul((1, 0, 0, 1, shift, 0), tm)
                        else:
                            tm = self._show(element, gs, tm, OpRef(stream, index, item), current_mcid())
                # ---- paths
                elif op in (b"m", b"l", b"c", b"v", b"y", b"re", b"h"):
                    if path_start is None:
                        path_start = index
                    self._build_path(op, operands, gs.ctm, path)
                elif op in (b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
                    self._paint(op, path, gs, OpRef(stream, index), path_start if path_start is not None else index)
                    self._clip(path, gs, clip_next)
                    path, path_start, clip_next = [], None, False
                elif op == b"n":
                    self._clip(path, gs, clip_next)
                    path, path_start, clip_next = [], None, False
                elif op in (b"W", b"W*"):
                    clip_next = True          # the path becomes the clip when it is next painted or ended
                # ---- XObjects and images
                elif op == b"Do":
                    self._do(operands[0], resources, stream, gs, depth)
                elif op == b"INLINE IMAGE":
                    corners = [apply(gs.ctm, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))]
                    self.out.images.append(Image(_bbox(corners), OpRef(stream, index)))
                    self._cover(_bbox(corners), gs)
            except (IndexError, KeyError, TypeError, ValueError, AttributeError, ZeroDivisionError, OverflowError):
                self.out.broken += 1          # an operand of the wrong type: skip it, and say the page is broken

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _ext_gstate(name, resources, gs: _GState) -> None:
        states = resources.get("/ExtGState") if resources is not None else None
        state = states.get_object().get(name) if states is not None else None
        if state is None:
            return
        state = state.get_object()
        if "/ca" in state:
            gs.fill_alpha = _num(state["/ca"])
        if "/CA" in state:
            gs.stroke_alpha = _num(state["/CA"])

    def _mcid(self, operands, resources) -> int | None:
        if len(operands) < 2:
            return None
        props = operands[1]
        if isinstance(props, NameObject) and resources is not None and "/Properties" in resources:
            props = resources["/Properties"].get_object().get(props)
            props = props.get_object() if props is not None else None
        if isinstance(props, DictionaryObject) and "/MCID" in props:
            return int(props["/MCID"])
        return None

    def _show(self, string, gs: _GState, tm: Matrix, ref: OpRef, mcid: int | None) -> Matrix:
        font = gs.font
        if font is None:
            return tm
        data = _string_bytes(string)
        size, th = gs.font_size, gs.h_scale
        visible = _text_shows(gs)
        for char_no, gc in enumerate(font.decode(data)):
            trm = mul(mul((size * th, 0, 0, size, 0, gs.rise), tm), gs.ctm)
            if gc.box is not None:
                x0, y0, x1, y1 = gc.box
            else:
                x0, y0, x1, y1 = 0.0, font.descent, gc.width, font.ascent
            corners = [apply(trm, x, y) for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
            shows = visible and _inside_clip(_bbox(corners), gs.clip)
            tm_ctm = mul(tm, gs.ctm)
            eff_size = abs(size) * (tm_ctm[2] ** 2 + tm_ctm[3] ** 2) ** 0.5
            origin = apply(trm, 0, 0)
            end = apply(trm, gc.width, 0)
            self.out.glyphs.append(Glyph(
                i=self.glyph_count, ch=gc.ch, code=gc.code, bbox=_bbox(corners), size=eff_size,
                font=font.name, font_resource=font.resource, matrix=trm, origin=origin,
                advance=((end[0] - origin[0]) ** 2 + (end[1] - origin[1]) ** 2) ** 0.5,
                op=OpRef(ref.stream, ref.index, ref.item, char_no, 2 if font.two_byte else 1), mcid=mcid,
                visible=shows,
                tight=gc.box is not None,
            ))
            self.glyph_count += 1
            tx = (gc.width * size + gs.char_space + (gs.word_space if gc.is_space else 0.0)) * th
            tm = mul((1, 0, 0, 1, tx, 0), tm)
        return tm

    @staticmethod
    def _build_path(op: bytes, operands, ctm: Matrix, path: list) -> None:
        vals = [_num(v) for v in operands]
        if op == b"m":
            path.append([apply(ctm, vals[0], vals[1])])
        elif op == b"re":
            x, y, w, h = vals
            path.append([apply(ctm, x, y), apply(ctm, x + w, y), apply(ctm, x + w, y + h), apply(ctm, x, y + h)])
        elif op == b"h":
            if path and path[-1]:
                path[-1].append(path[-1][0])
        else:
            if not path:
                path.append([])
            pts = [apply(ctm, vals[k], vals[k + 1]) for k in range(0, len(vals), 2)]
            path[-1].extend(pts)

    def _paint(self, op: bytes, path, gs: _GState, ref: OpRef, start: int) -> None:
        points = [p for sub in path for p in sub]
        if not points:
            return
        stroked = op in (b"S", b"s", b"B", b"B*", b"b", b"b*")
        filled = op not in (b"S", b"s")
        x0, y0, x1, y1 = _bbox(points)
        scale = (abs(gs.ctm[0] * gs.ctm[3] - gs.ctm[1] * gs.ctm[2])) ** 0.5
        pen = gs.line_width * scale if stroked else 0.0
        if stroked:
            x0, y0, x1, y1 = x0 - pen / 2, y0 - pen / 2, x1 + pen / 2, y1 + pen / 2
        w, h = x1 - x0, y1 - y0
        visible = not ((filled and gs.fill_white) or (not filled and gs.stroke_white)) and \
            (gs.fill_alpha if filled else gs.stroke_alpha) > FAINT and _inside_clip((x0, y0, x1, y1), gs.clip)
        if filled:
            self._cover((x0, y0, x1, y1), gs)
        kind = None
        if h <= THIN_MAX and w >= BAR_MIN_LENGTH:
            kind, thickness = "hbar", h
        elif w <= THIN_MAX and h >= BAR_MIN_LENGTH:
            kind, thickness = "vbar", w
        elif stroked and len(points) >= 2 and max(w, h) <= SMALL_PATH_MAX:
            if len(points) == 2:
                kind, thickness = "bar", pen
            else:
                kind, thickness = "path", pen
        if kind is None and max(w, h) <= SMALL_PATH_MAX and min(w, h) > 0:
            kind, thickness = "shape", min(w, h)     # a letter or sign drawn as a shape: nothing can read it, but it is there
        if kind is None:
            self.out.drawn.append(Line(kind="big", bbox=(x0, y0, x1, y1), thickness=pen, points=tuple(points), op=ref,
                                       start=start, visible=visible))
            return
        self.out.lines.append(Line(kind=kind, bbox=(x0, y0, x1, y1), thickness=thickness,
                                   points=tuple(points), op=ref, start=start, visible=visible))

    @staticmethod
    def _clip(path, gs: _GState, clip_next: bool) -> None:
        points = [p for sub in path for p in sub]
        if not clip_next or not points:
            return
        x0, y0, x1, y1 = _bbox(points)
        if gs.clip is not None:
            cx0, cy0, cx1, cy1 = gs.clip
            x0, y0, x1, y1 = max(x0, cx0), max(y0, cy0), min(x1, cx1), min(y1, cy1)
        gs.clip = (x0, y0, x1, y1)

    def _cover(self, box: tuple[float, float, float, float], gs: _GState) -> None:
        """A filled shape or a picture painted after a glyph and over its middle may hide it (a white box over a
        digit, a picture pasted over an answer). The reader does not trust readings that use such a glyph."""
        if gs.fill_alpha <= FAINT or not _inside_clip(box, gs.clip):
            return
        x0, y0, x1, y1 = box
        if x1 - x0 < COVER_MIN or y1 - y0 < COVER_MIN:
            return
        for g in self.out.glyphs:
            gx0, gy0, gx1, gy1 = g.bbox
            cx, cy = (gx0 + gx1) / 2, (gy0 + gy1) / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1 and x1 - x0 >= 0.5 * (gx1 - gx0) and y1 - y0 >= 0.5 * (gy1 - gy0):
                self.out.covered.add(g.i)

    def _do(self, name, resources, stream, gs: _GState, depth: int) -> None:
        xobjects = resources.get("/XObject") if resources is not None else None
        if xobjects is None:
            return
        ref = xobjects.get_object().get(name)
        if ref is None:
            return
        xobj = ref.get_object()
        subtype = xobj.get("/Subtype")
        if subtype == "/Image":
            corners = [apply(gs.ctm, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))]
            self.out.images.append(Image(_bbox(corners), OpRef(stream, -1)))
            self._cover(_bbox(corners), gs)
            return
        if subtype != "/Form":
            return
        inner = gs.copy()
        matrix = tuple(_num(v) for v in xobj.get("/Matrix", IDENTITY))
        inner.ctm = mul(matrix, gs.ctm)
        form_res = xobj.get("/Resources")
        form_res = form_res.get_object() if form_res is not None else resources
        path = stream + (str(name),)
        self.out.forms[path] = ref
        self.walk(ContentStream(xobj, self.doc), form_res, path, inner, depth + 1)


def _text_shows(gs: _GState) -> bool:
    """Text paints with its fill colour (modes 0, 4), its outline colour (1, 5), both (2, 6) or not at all (3, 7)."""
    fill = not gs.fill_white and gs.fill_alpha > FAINT
    stroke = not gs.stroke_white and gs.stroke_alpha > FAINT
    mode = gs.render_mode
    if mode in (0, 4):
        return fill
    if mode in (1, 5):
        return stroke
    if mode in (2, 6):
        return fill or stroke
    return False


def _inside_clip(box: tuple[float, float, float, float], clip) -> bool:
    """False only when the box lies wholly outside the clip's outer box, so it surely cannot show."""
    if clip is None:
        return True
    x0, y0, x1, y1 = box
    cx0, cy0, cx1, cy1 = clip
    return x1 >= cx0 and x0 <= cx1 and y1 >= cy0 and y0 <= cy1


def read_page(doc, page, page_number: int) -> PageContent:
    walker = _Walker(doc, page, page_number)
    resources = page.get("/Resources")
    resources = resources.get_object() if resources is not None else DictionaryObject()
    content = page.get_contents()
    if content is not None and not isinstance(content, ContentStream):
        content = ContentStream(content, doc)
    walker.walk(content, resources, (), _GState())
    return walker.out


def read_pages(pdf_bytes: bytes, pages: list[int] | None = None) -> list[PageContent]:
    """Read glyphs and lines for the given 1-based pages (all pages if None)."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    numbers = pages or list(range(1, len(reader.pages) + 1))
    return [read_page(reader, reader.pages[n - 1], n) for n in numbers]
