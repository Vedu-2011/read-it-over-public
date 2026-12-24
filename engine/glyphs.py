"""Glyph reader: walk a page's content stream (and the Form XObjects it draws) and return every glyph
with its text, box, size, font, matrix and the exact show-operator that drew it, plus thin bars and
small line paths that could be fraction bars or root signs.

Coordinates are PDF points in the page's default user space (origin bottom-left).
Pure Python on top of pypdf, so it runs in the browser through Pyodide.
"""
from __future__ import annotations

import io
import logging
import re
import math
from dataclasses import asdict, dataclass, field, replace

import numpy as np
from pypdf import PdfReader
from pypdf.generic import ContentStream, DictionaryObject, NameObject

from . import hiding, ink
from .fonts import Font, load_font

Matrix = tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

THIN_MAX = 2.0          # a bar is at most this thick (points)
BAR_MIN_LENGTH = 3.0    # and at least this long
GAMMA_RANGE = (0.9, 2.6)  # CalGray / CalRGB gammas real files use; others change how dark a colour looks
SMALL_PATH_MAX = 120.0  # stroked polylines this small may be root signs
UPRIGHT_SLOP = 0.5      # a straight piece of a big path whose ends differ this little sideways (points) stands upright
UPRIGHT_MIN = 4.0       # and is at least this tall (points)
CAP = 0.70              # digit height in font sizes: a letter's ink box runs from its baseline to here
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
    math_letter: bool = False   # the file says this is a math-style letter (𝑥): a variable, never part of a word

    def to_contract(self) -> dict:
        return {"i": self.i, "ch": self.ch, "bbox": [round(v, 3) for v in self.bbox],
                "size": round(self.size, 3), "font": self.font}


HANG = (0.5, 1.0)      # the marks under a hanging root sign have their baseline this far under the sign's, em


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
    # big paths and stroked "path" lines: (x, y0, y1) of each upright straight piece, such as the column rules of a
    # table drawn as one path or as boxes
    uprights: tuple[tuple[float, float, float], ...] = ()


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
    unsure: dict[int, str] = field(default_factory=dict)  # glyphs that may not show: why ("faint", "cut", "layer", "note")
    pieces: list[Line] = field(default_factory=list)  # small parts of bigger paint nobody can read: a short stroke in a
                                   # big path, a big path showing only through a small clip, a fill through clipped text
    notes: list[tuple[float, float, float, float]] = field(default_factory=list)  # notes a viewer draws on top
    labels: set[int] = field(default_factory=set)    # glyphs of list labels, "4)" (engine/labels.py, set by find_math)
    maybe_labels: dict[int, str] = field(default_factory=dict)  # glyphs that may be a list label: why
    open_signs: set[int] = field(default_factory=set)
    answer_signs: set[int] = field(default_factory=set)   # an "=" with a drawn answer line right after it  # an "=" with blank paper after it, a place to write (set by find_math)

    def text(self) -> str:
        return "".join(g.ch if g.ch is not None else "\ufffd" for g in self.glyphs)

    def marks_near(self, lo: float, hi: float) -> list[Glyph]:
        """The visible, not blank glyphs that reach the heights lo to hi (with a letter's height to spare, so callers
        still test exactly), in the page's order. A dense page is asked this many times for every expression."""
        rows = self.__dict__.get("_rows")
        if rows is None or rows[0] != self.glyphs:       # quick: the same glyph objects compare by identity
            seen = [g for g in self.glyphs if g.visible and (g.ch is None or g.ch.strip())]
            low = np.array([min(g.bbox[1], g.bbox[3], g.origin[1]) - abs(g.size) for g in seen], dtype=float)
            high = np.array([max(g.bbox[1], g.bbox[3], g.origin[1]) + abs(g.size) for g in seen], dtype=float)
            rows = self.__dict__["_rows"] = (list(self.glyphs), seen, low, high)
        _, seen, low, high = rows
        return [seen[k] for k in np.flatnonzero(~((high < min(lo, hi)) | (low > max(lo, hi)))).tolist()]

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
    outlines: tuple = ()            # clip paths that are not plain rectangles: ((polygons, even_odd), ...)
    fill_lum: float | None = 0.0    # how light the fill colour is, 0 black to 1 white (None: unknown)
    stroke_lum: float | None = 0.0
    fill_cs_def: object = None      # the colour space array, for Indexed palettes and tint functions
    stroke_cs_def: object = None
    dashed: bool = False            # strokes are drawn as dashes: an outline-only letter may show only in parts
    soft_mask: bool = False         # a soft mask is on: what shows depends on another drawing
    transfer: bool = False          # a transfer function is on: it may turn any colour white
    group_fill: float = 1.0         # see-through share of the transparency groups this is drawn inside
    group_stroke: float = 1.0
    blend: bool = False             # a blend mode other than Normal: white may print dark, any colour may vanish
    clip_glyphs: tuple = ()         # boxes of hidden letters (render mode 7) in the clip: paint now draws them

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
        return _device({"G": "DeviceGray", "RGB": "DeviceRGB", "CMYK": "DeviceCMYK"}.get(name_str, name_str), resources)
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
    if family in ("CalGray", "CalRGB"):
        gamma = cs[1].get_object().get("/Gamma") if len(cs) > 1 else None
        gammas = gamma if isinstance(gamma, list) else [gamma] if gamma is not None else []
        if any(not isinstance(g, (int, float)) or not GAMMA_RANGE[0] <= float(g) <= GAMMA_RANGE[1] for g in gammas):
            return "Other"                    # a strange gamma can turn dark grey into nearly white
        return "DeviceGray" if family == "CalGray" else "DeviceRGB"
    if family == "Lab":
        return "Lab"
    return family


def _device(kind: str, resources) -> str:
    """A page may swap a device colour space for its own (/DefaultGray, /DefaultRGB, /DefaultCMYK): then the colour
    numbers no longer say how dark the paint is. An ICC profile with the same number of parts keeps their meaning,
    the same as an ICCBased space the page names itself (printed test papers carry /DefaultCMYK like this)."""
    spaces = resources.get("/ColorSpace") if resources is not None else None
    if kind.startswith("Device") and spaces is not None and "/Default" + kind[6:] in spaces.get_object():
        return kind if _same_profile(spaces.get_object()["/Default" + kind[6:]], kind) else "Other"
    return kind


def _same_profile(space, kind: str) -> bool:
    """A Default space that is an ICC profile with as many parts as the device space it stands in for."""
    try:
        space = space.get_object()
        if not (isinstance(space, list) and len(space) > 1 and str(space[0]) == "/ICCBased"):
            return False
        profile = space[1].get_object()
        # a viewer that cannot use the profile falls back on /Alternate, so that must be the plain space too
        return int(profile.get("/N", 0)) == DEVICE_PARTS[kind] and \
            ("/Alternate" not in profile or profile["/Alternate"] == "/" + kind)
    except (TypeError, ValueError, AttributeError, KeyError):
        return False


DEVICE_PARTS = {"DeviceGray": 1, "DeviceRGB": 3, "DeviceCMYK": 4}


class _Walker:
    def __init__(self, reader_or_writer, page, page_number: int):
        self.doc = reader_or_writer
        self.page = page
        box = page.mediabox
        self.out = PageContent(page=page_number, mediabox=tuple(float(v) for v in box))
        self.font_cache: dict[int, Font] = {}
        self.glyph_count = 0
        self.root = ink.document_root(reader_or_writer)
        self.layer_off = 0             # inside this many layers that are off
        self.layer_unsure = 0          # inside this many layers the reader cannot work out
        self.text_clip: list | None = None   # (box, shows) of text drawn in a clipping mode (4-7) since BT
        self.ink_boxes: list = []      # per glyph: the box its ink can reach (None for a blank)
        self._reach = np.empty((4, 256))   # the same with the glyph's own box, one column per glyph, for _touched
        self._reached = 0              # how many glyphs are in it so far
        self.fills: list = []          # filled areas in drawing order, for text painted in the colour under it
        self.text_lum: dict[int, float] = {}   # lightness of each visible letter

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
            ops, bad_numbers = _parse(content)
        except Exception:  # noqa: BLE001 (pypdf raises many kinds for a stream it cannot parse; all mean the same here)
            self.out.broken += 1              # the drawing commands cannot be parsed at all
            return
        self.out.broken += bad_numbers        # pypdf reads "158.724.5" as 0; a viewer may read 158.724
        stack: list[_GState] = []
        mc_stack: list[tuple[int | None, str | None]] = []
        tm = tlm = IDENTITY
        path: list[list[tuple[float, float]]] = []
        flat: list[list[tuple[float, float]]] = []
        path_start: int | None = None
        clip_next = False

        def current_mcid() -> int | None:
            for m, _ in reversed(mc_stack):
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
                elif op == b"d":
                    pattern = operands[0] if operands and isinstance(operands[0], list) else []
                    gs.dashed = any(_num(v) > 0 for v in pattern)
                elif op in (b"cs", b"CS"):
                    _set_space(gs, op == b"cs", _colorspace_kind(operands[0], resources),
                               ink.colour_def(operands[0], resources))
                elif op in (b"g", b"rg", b"k", b"G", b"RG", b"K"):
                    fill = op in (b"g", b"rg", b"k")
                    kind = _device(_CS_FOR_OP[op], resources)
                    setattr(gs, "fill_cs" if fill else "stroke_cs", kind)
                    _set_colour(gs, fill, kind, operands)
                elif op in (b"sc", b"scn", b"SC", b"SCN"):
                    fill = op in (b"sc", b"scn")
                    _set_colour(gs, fill, gs.fill_cs if fill else gs.stroke_cs, operands)
                # ---- marked content
                elif op == b"BMC":
                    mc_stack.append((None, None))
                elif op == b"BDC":
                    layer = ink.layer_state(self._props(operands, resources), self.root) \
                        if str(operands[0]) == "/OC" else None
                    mc_stack.append((self._mcid(operands, resources), layer))
                    self._enter_layer(layer, +1)
                elif op == b"EMC":
                    if mc_stack:
                        self._enter_layer(mc_stack.pop()[1], -1)
                # ---- text state
                elif op == b"BT":
                    tm = tlm = IDENTITY
                    self.text_clip = []
                elif op == b"ET":
                    self._end_text_clip(gs)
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
                    self._build_path(op, operands, gs.ctm, path, flat)
                elif op in (b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
                    self._paint(op, path, gs, OpRef(stream, index), path_start if path_start is not None else index,
                                flat)
                    self._clip(path, gs, clip_next, flat)
                    path, flat, path_start, clip_next = [], [], None, False
                elif op == b"n":
                    self._clip(path, gs, clip_next, flat)
                    path, flat, path_start, clip_next = [], [], None, False
                elif op in (b"W", b"W*"):
                    clip_next = op            # the path becomes the clip when it is next painted or ended
                elif op == b"sh":
                    if not self.layer_off:    # a shading fills the whole clip (or page) like a filled box
                        self._cover(gs.clip or self.out.mediabox, gs, part=True)
                        self._fill_under(gs.clip or self.out.mediabox, None, gs, known=False)
                        self._paint_clip_glyphs(gs, OpRef(stream, index))
                # ---- XObjects and images
                elif op == b"Do":
                    self._do(operands[0], resources, stream, gs, depth)
                elif op == b"INLINE IMAGE":
                    corners = [apply(gs.ctm, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))]
                    self._image(_bbox(corners), OpRef(stream, index), gs)
            except (IndexError, KeyError, TypeError, ValueError, AttributeError, ZeroDivisionError, OverflowError):
                self.out.broken += 1          # an operand of the wrong type: skip it, and say the page is broken
        for _, layer in mc_stack:             # marked content left open at the end of a stream ends with it
            self._enter_layer(layer, -1)

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _ext_gstate(name, resources, gs: _GState) -> None:
        states = resources.get("/ExtGState") if resources is not None else None
        state = states.get_object().get(name) if states is not None else None
        if state is None:
            return
        state = state.get_object()
        if "/ca" in state:
            gs.fill_alpha = _num(state["/ca"]) * gs.group_fill
        if "/CA" in state:
            gs.stroke_alpha = _num(state["/CA"]) * gs.group_stroke
        if "/SMask" in state:
            gs.soft_mask = str(state["/SMask"]) != "/None"
        if "/LW" in state:
            gs.line_width = _num(state["/LW"])
        if "/D" in state:
            dash = state["/D"].get_object()
            pattern = dash[0].get_object() if isinstance(dash, list) and dash else []
            gs.dashed = isinstance(pattern, list) and any(_num(v) > 0 for v in pattern)
        for key in ("/TR", "/TR2"):
            if key in state:
                gs.transfer = str(state[key]) not in ("/Identity", "/Default")
        if "/BM" in state:
            modes = state["/BM"].get_object()
            modes = modes if isinstance(modes, list) else [modes]
            gs.blend = not modes or any(str(m) not in ("/Normal", "/Compatible") for m in modes)

    @staticmethod
    def _props(operands, resources):
        if len(operands) < 2:
            return None
        props = operands[1]
        if isinstance(props, NameObject) and resources is not None and "/Properties" in resources:
            props = resources["/Properties"].get_object().get(props)
            props = props.get_object() if props is not None else None
        return props

    def _mcid(self, operands, resources) -> int | None:
        props = self._props(operands, resources)
        if isinstance(props, DictionaryObject) and "/MCID" in props:
            return int(props["/MCID"])
        return None

    def _enter_layer(self, layer: str | None, step: int) -> None:
        if layer == "off":
            self.layer_off = max(0, self.layer_off + step)
        elif layer == "unsure":
            self.layer_unsure = max(0, self.layer_unsure + step)

    def _end_text_clip(self, gs: _GState) -> None:
        """Text drawn in modes 4-7 adds its outline to the clip at ET: later marks show only inside the letters."""
        shown, self.text_clip = self.text_clip, None
        if not shown:
            return
        boxes = [box for box, _ in shown]
        gs.clip_glyphs = gs.clip_glyphs + tuple(box for box, shows in shown if not shows)
        polys = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)] for x0, y0, x1, y1 in boxes]
        gs.outlines = gs.outlines + ((None, False),)   # the letters' outlines, not their boxes: cannot be tested
        gs.clip = _intersect(gs.clip, _bbox([p for poly in polys for p in poly]))

    def _show(self, string, gs: _GState, tm: Matrix, ref: OpRef, mcid: int | None) -> Matrix:
        font = gs.font
        if font is None:
            if _string_bytes(string):
                self.out.broken += 1          # no such font here, but a viewer still draws the text in some font
            return tm
        data = _string_bytes(string)
        size, th = gs.font_size, gs.h_scale
        visible = (_text_shows(gs) or gs.blend and gs.render_mode not in (3, 7)) and not self.layer_off
        for char_no, gc in enumerate(font.decode(data)):
            trm = mul(mul((size * th, 0, 0, size, 0, gs.rise), tm), gs.ctm)
            if gc.box is not None:
                x0, y0, x1, y1 = gc.box
            else:
                x0, y0, x1, y1 = 0.0, font.descent, gc.width, font.ascent
            corners = [apply(trm, x, y) for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
            box = _bbox(corners)
            shows = visible and _inside_clip(box, gs.clip)
            if gs.render_mode >= 4 and self.text_clip is not None:
                self.text_clip.append((box, shows))
            blank = gc.ch is not None and not gc.ch.strip()
            ix0, iy0, ix1, iy1 = gc.box if gc.box is not None else (0.0, 0.0, gc.width, CAP)
            ink_box = None if blank else _bbox([apply(trm, x, y) for x, y in ((ix0, iy0), (ix1, iy0), (ix0, iy1), (ix1, iy1))])
            if shows and not blank:
                why = "drawn" if gc.code in font.unfollowed else "turned" if font.turned else \
                    "layer" if self.layer_unsure else "faint" if _text_faint(gs) else \
                    "colour" if _colour_unknown(gs) else "mask" if gs.soft_mask or gs.transfer or gs.blend else \
                    "dash" if gs.dashed and gs.render_mode in (1, 2, 5, 6) else \
                    "cut" if ink.clip_test(box, gs.clip, gs.outlines, ink_box) != "in" else None
                if why:
                    self.out.unsure[self.glyph_count] = why
                lum = gs.stroke_lum if gs.render_mode in (1, 5) else gs.fill_lum
                if lum is not None:
                    self.text_lum[self.glyph_count] = lum
            elif gs.render_mode in (0, 2, 4, 6) and gs.fill_white and gs.fill_alpha > FAINT and not self.layer_off:
                self._cover(box, gs)          # an opaque white letter or box hides what was drawn under it
                if ink_box is not None:
                    self._cover(ink_box, gs, part=True)
            self.ink_boxes.append(ink_box)
            tm_ctm = mul(tm, gs.ctm)
            # x * x and sqrt, never **: powers differ in the last bit between the browser and the desktop
            eff_size = abs(size) * math.sqrt(tm_ctm[2] * tm_ctm[2] + tm_ctm[3] * tm_ctm[3])
            origin = apply(trm, 0, 0)
            end = apply(trm, gc.width, 0)
            self.out.glyphs.append(Glyph(
                i=self.glyph_count, ch=gc.ch, code=gc.code, bbox=box, size=eff_size,
                font=font.name, font_resource=font.resource, matrix=trm, origin=origin,
                advance=math.sqrt((end[0] - origin[0]) * (end[0] - origin[0]) + (end[1] - origin[1]) * (end[1] - origin[1])),
                op=OpRef(ref.stream, ref.index, ref.item, char_no, 2 if font.two_byte else 1), mcid=mcid,
                visible=shows,
                tight=gc.box is not None,
                math_letter=gc.code in font.math_letters,
            ))
            self.glyph_count += 1
            tx = (gc.width * size + gs.char_space + (gs.word_space if gc.is_space else 0.0)) * th
            tm = mul((1, 0, 0, 1, tx, 0), tm)
        return tm

    @staticmethod
    def _build_path(op: bytes, operands, ctm: Matrix, path: list, flat: list) -> None:
        """path keeps a curve's control points (its outer bounds); flat follows the curve itself, for pen lines."""
        vals = [_num(v) for v in operands]
        if op == b"m":
            path.append([apply(ctm, vals[0], vals[1])])
            flat.append(list(path[-1]))
        elif op == b"re":
            x, y, w, h = vals
            path.append([apply(ctm, x, y), apply(ctm, x + w, y), apply(ctm, x + w, y + h), apply(ctm, x, y + h)])
            flat.append(path[-1] + [path[-1][0]])     # a rectangle is a closed path
        elif op == b"h":
            if path and path[-1]:
                path[-1].append(path[-1][0])
                flat[-1].append(flat[-1][0])
        else:
            if not path:
                path.append([])
                flat.append([])
            pts = [apply(ctm, vals[k], vals[k + 1]) for k in range(0, len(vals), 2)]
            start = flat[-1][-1] if flat[-1] else pts[0]
            path[-1].extend(pts)
            if op == b"v":
                pts = [start] + pts
            elif op == b"y":
                pts = pts + [pts[-1]]
            flat[-1].extend(_bezier(start, *pts) if len(pts) == 3 else pts)

    def _paint(self, op: bytes, path, gs: _GState, ref: OpRef, start: int, flat=None) -> None:
        points = [p for sub in path for p in sub]
        if not points:
            return
        stroked = op in (b"S", b"s", b"B", b"B*", b"b", b"b*")
        filled = op not in (b"S", b"s")
        x0, y0, x1, y1 = _bbox(points)
        scale = math.sqrt(abs(gs.ctm[0] * gs.ctm[3] - gs.ctm[1] * gs.ctm[2]))
        pen = gs.line_width * scale if stroked else 0.0
        if stroked:
            x0, y0, x1, y1 = x0 - pen / 2, y0 - pen / 2, x1 + pen / 2, y1 + pen / 2
        w, h = x1 - x0, y1 - y0
        white = (filled and gs.fill_white) or (not filled and gs.stroke_white)
        visible = not (white and not gs.blend) and not self.layer_off and \
            (gs.fill_alpha if filled else gs.stroke_alpha) > FAINT and _inside_clip((x0, y0, x1, y1), gs.clip)
        if filled and not self.layer_off:
            polys = [sub for sub in path if len(sub) >= 3]
            outline = ink.outline(polys, op in (b"f*", b"B*", b"b*"))
            self._cover((x0, y0, x1, y1), gs, part=True, outline=outline)
            self._fill_under((x0, y0, x1, y1), outline, gs)
        if not self.layer_off:
            self._paint_clip_glyphs(gs, ref)
        if stroked and not self.layer_off and gs.stroke_alpha > FAINT and _inside_clip((x0, y0, x1, y1), gs.clip):
            self._stroke_cover(flat or path, pen, closed=op in (b"s", b"b", b"b*"))
        kind, thickness = _kind(w, h, stroked, len(points), pen)
        if kind is None:
            ups = _uprights(flat or path, filled or op in (b"s", b"b", b"b*")) if visible else ()
            self.out.drawn.append(Line(kind="big", bbox=(x0, y0, x1, y1), thickness=pen, points=tuple(points), op=ref,
                                       start=start, visible=visible, uprights=ups))
            if visible:
                self._pieces(path, (x0, y0, x1, y1), gs, stroked, pen, ref, start)
            return
        ups = _uprights(flat or path, filled or op in (b"s", b"b", b"b*")) if kind in ("path", "shape") and visible else ()
        self.out.lines.append(Line(kind=kind, bbox=(x0, y0, x1, y1), thickness=thickness,
                                   points=tuple(points), op=ref, start=start, visible=visible, uprights=ups))

    def _pieces(self, path, box, gs: _GState, stroked: bool, pen: float, ref: OpRef, start: int) -> None:
        """A big path can still put a small mark next to the math: one short part of it (a stroke through a minus sign
        drawn with a far-away dot), or the little of it a small clip lets through."""
        parts = []
        if len(path) > 1:
            for sub in path:
                if sub:
                    b = _bbox(sub)
                    parts.append(((b[0] - pen / 2, b[1] - pen / 2, b[2] + pen / 2, b[3] + pen / 2), sub))
        if gs.clip is not None:
            shown = _intersect(gs.clip, box)
            if shown[2] - shown[0] <= SMALL_PATH_MAX and shown[3] - shown[1] <= SMALL_PATH_MAX:
                parts = [(shown, [p for sub in path for p in sub])]
        for b, pts in parts:
            if gs.clip is not None:
                b = _intersect(gs.clip, b)
            w, h = b[2] - b[0], b[3] - b[1]
            if w < 0 or h < 0 or max(w, h) > SMALL_PATH_MAX:
                continue
            kind, thickness = _kind(w, h, stroked, len(pts), pen)
            self.out.pieces.append(Line(kind=kind or "shape", bbox=b, thickness=thickness or pen, points=tuple(pts),
                                        op=ref, start=start, visible=True))

    def _paint_clip_glyphs(self, gs: _GState, ref: OpRef) -> None:
        """Paint through a clip made of hidden letters draws those letters: they are marks nobody has read."""
        for b in gs.clip_glyphs:
            self.out.pieces.append(Line(kind="shape", bbox=b, thickness=min(b[2] - b[0], b[3] - b[1]),
                                        points=(), op=ref, start=ref.index, visible=True))

    def _image(self, box, ref: OpRef, gs: _GState) -> None:
        self.out.images.append(Image(box, ref))
        self._cover(box, gs, part=True)
        self._fill_under(box, None, gs, known=False)
        self._paint_clip_glyphs(gs, ref)

    def _fill_under(self, box, outline, gs: _GState, known: bool = True) -> None:
        """Keep the filled areas text may later be printed on, with how light they look (hiding.UNKNOWN when nobody
        can say: a shading, a pattern, a blend or a soft mask). A see-through fill is mixed with a white page."""
        if box[2] - box[0] < hiding.BAND_MIN or box[3] - box[1] < hiding.BAND_MIN or gs.fill_alpha <= FAINT:
            return
        if not known or gs.fill_lum is None or gs.blend or gs.soft_mask:
            lum = hiding.UNKNOWN
        else:
            lum = gs.fill_alpha * gs.fill_lum + (1 - gs.fill_alpha)
        polys, even_odd = outline if outline is not None else (None, False)
        if outline is not None and polys is not None and ink.is_plain_rect([list(p) for p in polys]):
            polys = None
        self.fills.append((self.glyph_count, box, lum, polys, even_odd))

    @staticmethod
    def _clip(path, gs: _GState, clip_next, flat=None) -> None:
        points = [p for sub in path for p in sub]
        if not clip_next or not points:
            return
        gs.clip = _intersect(gs.clip, _bbox(points))
        polys = [sub for sub in (flat or path) if len(sub) >= 2]     # the curve itself, not its control points
        if not ink.is_plain_rect(polys):
            gs.outlines = gs.outlines + (ink.outline(polys, clip_next == b"W*"),)

    def _touched(self, x0: float, y0: float, x1: float, y1: float) -> list:
        """(glyph, ink box) of the glyphs printed so far whose box touches this one, in order. A page with thousands
        of small strokes (a graph, a drawn frame) asks this for every one of them."""
        n = len(self.out.glyphs)
        if n > self._reach.shape[1]:
            grown = np.empty((4, 2 * n))
            grown[:, :self._reached] = self._reach[:, :self._reached]
            self._reach = grown
        for k in range(self._reached, n):
            a, b = self.out.glyphs[k].bbox, self.ink_boxes[k] or self.out.glyphs[k].bbox
            self._reach[:, k] = (min(a[0], a[2], b[0], b[2]), min(a[1], a[3], b[1], b[3]),
                                 max(a[0], a[2], b[0], b[2]), max(a[1], a[3], b[1], b[3]))
        self._reached = n
        r = self._reach[:, :n]
        near = np.flatnonzero(~((r[2] < x0) | (r[0] > x1) | (r[3] < y0) | (r[1] > y1)))
        return [(self.out.glyphs[k], self.ink_boxes[k]) for k in near.tolist()]

    def _stroke_cover(self, path, pen: float, closed: bool) -> None:
        """A thick stroked line over the middle of a glyph hides it, whatever its colour (a white pen over a digit).
        A pen line over only part of a letter's ink can change its shape (a short white stroke over the upright of
        a + leaves a minus sign), so that counts too."""
        segments = []
        for sub in path:
            pts = sub + [sub[0]] if closed and len(sub) >= 3 else sub
            segments += list(zip(pts, pts[1:]))
        if not segments:
            return
        x0, y0, x1, y1 = _bbox([p for sub in path for p in sub])
        x0, y0, x1, y1 = x0 - pen, y0 - pen, x1 + pen, y1 + pen
        for g, ink_box in self._touched(x0, y0, x1, y1):
            gx0, gy0, gx1, gy1 = g.bbox
            ux0, uy0, ux1, uy1 = _union(g.bbox, ink_box) if ink_box is not None else g.bbox
            if ux1 < x0 or ux0 > x1 or uy1 < y0 or uy0 > y1 or g.i in self.out.covered:
                continue
            centre = ((gx0 + gx1) / 2, (gy0 + gy1) / 2)
            if pen >= COVER_MIN and pen >= 0.5 * min(gx1 - gx0, gy1 - gy0) and \
                    any(ink.near_segment(centre, a, b, pen / 2) for a, b in segments):
                self.out.covered.add(g.i)
            elif ink_box is not None and g.visible and any(hiding.stroke_hides(a, b, pen, ink_box) for a, b in segments):
                self.out.covered.add(g.i)

    def _cover(self, box: tuple[float, float, float, float], gs: _GState, part: bool = False,
               outline=None) -> None:
        """A filled shape or a picture painted after a glyph and over its middle may hide it (a white box over a
        digit, a picture pasted over an answer). With part, paint over only some of a letter's ink counts too: two
        white specks on the upright of a + leave a minus sign. The reader does not trust readings that use it."""
        if gs.fill_alpha <= FAINT or not _inside_clip(box, gs.clip):
            return
        x0, y0, x1, y1 = box
        if x1 - x0 < COVER_MIN and y1 - y0 < COVER_MIN or not part and (x1 - x0 < COVER_MIN or y1 - y0 < COVER_MIN):
            return
        polys, even_odd = outline if outline is not None else (None, False)
        shown = _intersect(gs.clip, box)
        for g, ink_box in self._touched(x0, y0, x1, y1):
            if g.i in self.out.covered:
                continue
            gx0, gy0, gx1, gy1 = g.bbox
            cx, cy = (gx0 + gx1) / 2, (gy0 + gy1) / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1 and x1 - x0 >= 0.5 * (gx1 - gx0) and y1 - y0 >= 0.5 * (gy1 - gy0):
                self.out.covered.add(g.i)
            elif part and ink_box is not None and g.visible and hiding.part_hidden(shown, polys, even_odd, ink_box):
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
        layer = ink.layer_state(xobj["/OC"], self.root) if "/OC" in xobj else None
        if layer == "off" or self.layer_off:
            return                            # a picture or form in a layer that is off is not drawn
        if subtype == "/Image":
            corners = [apply(gs.ctm, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))]
            self._image(_bbox(corners), OpRef(stream, -1), gs)
            return
        if subtype != "/Form":
            return
        inner = gs.copy()
        if "/Group" in xobj:                  # a group is drawn whole, then made see-through by the outer alpha
            inner.group_fill, inner.group_stroke = gs.fill_alpha, gs.stroke_alpha
        matrix = tuple(_num(v) for v in xobj.get("/Matrix", IDENTITY))
        inner.ctm = mul(matrix, gs.ctm)
        if "/BBox" in xobj:                   # a form shows only what falls inside its own box
            bx0, by0, bx1, by1 = (_num(v) for v in xobj["/BBox"])
            corners = [apply(inner.ctm, x, y) for x, y in ((bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1))]
            self._clip([corners], inner, b"W")
        form_res = xobj.get("/Resources")
        form_res = form_res.get_object() if form_res is not None else resources
        path = stream + (str(name),)
        self.out.forms[path] = ref
        self._enter_layer(layer, +1)
        self.walk(ContentStream(xobj, self.doc), form_res, path, inner, depth + 1)
        self._enter_layer(layer, -1)


class _BadNumbers(logging.Handler):
    """Counts the numbers pypdf could not read and quietly turned into 0 while parsing a content stream."""
    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        if "invalid; use 0" in str(record.msg):
            self.count += 1


# A backslash in a string that pypdf keeps as a plain "\\" but a viewer reads another way: an octal code
# above \377 (a viewer keeps the low 8 bits) or a backslash before a letter that is not an escape (a viewer
# drops the backslash). The look-behind makes sure the backslash is not itself escaped.
_ODD_ESCAPE = re.compile(rb"(?<!\\)(?:\\\\)*\\(?:[4-7][0-7]{2}|[^nrtbf()\\0-7\r\n])")


def _odd_escapes(content) -> int:
    try:
        raw = content.get_data()
    except Exception:  # noqa: BLE001 (no raw bytes to check: walk() still parses the stream itself)
        return 0
    return len(_ODD_ESCAPE.findall(raw)) if b"\\" in raw else 0


def _parse(content):
    odd = _odd_escapes(content)
    logger = logging.getLogger("pypdf.generic._base")
    counter, level = _BadNumbers(), logger.level
    logger.addHandler(counter)
    if not logger.isEnabledFor(logging.WARNING):
        logger.setLevel(logging.WARNING)
    try:
        return content.operations, counter.count + odd
    finally:
        logger.removeHandler(counter)
        logger.setLevel(level)


def _set_space(gs: _GState, fill: bool, kind: str, cs_def) -> None:
    """cs / CS: a new colour space starts at its first colour, black for most, palette entry 0 for Indexed."""
    prefix = "fill" if fill else "stroke"
    setattr(gs, f"{prefix}_cs", kind)
    setattr(gs, f"{prefix}_cs_def", cs_def)
    setattr(gs, f"{prefix}_white", False)
    setattr(gs, f"{prefix}_lum", 0.0 if kind not in ("Pattern", "Other") else None)
    if kind == "Indexed":
        _set_colour(gs, fill, kind, [0])
    elif kind in ("Separation", "DeviceN"):   # these start at full tint, which the tint function may make white
        try:
            names = cs_def[1].get_object()
            count = len(names) if isinstance(names, list) else 1
        except (IndexError, TypeError, AttributeError):
            count = 1
        _set_colour(gs, fill, kind, [1.0] * count)


def _set_colour(gs: _GState, fill: bool, kind: str, operands) -> None:
    prefix = "fill" if fill else "stroke"
    try:
        vals = [float(v) for v in operands if not isinstance(v, NameObject)]
    except (TypeError, ValueError):
        vals = []
    if kind == "Indexed":
        found = ink.palette_colour(getattr(gs, f"{prefix}_cs_def"), vals[0]) if vals else None
        kind, vals = found if found else ("Other", [])
    elif kind in ("Separation", "DeviceN"):
        found = ink.tint_colour(getattr(gs, f"{prefix}_cs_def"), vals)
        kind, vals = found if found else ("Other", [])
    setattr(gs, f"{prefix}_white", ink.is_white(kind, vals))
    setattr(gs, f"{prefix}_lum", ink.lightness(kind, vals))


def _text_faint(gs: _GState) -> bool:
    """Text so pale or see-through that a person can hardly see it on white paper."""
    def faint(lum, alpha):
        return alpha < ink.THIN_ALPHA or (lum is not None and lum >= ink.PALE)
    fill, stroke = faint(gs.fill_lum, gs.fill_alpha), faint(gs.stroke_lum, gs.stroke_alpha)
    mode = gs.render_mode
    if mode in (0, 4):
        return fill
    if mode in (1, 5):
        return stroke
    return fill and stroke


def _colour_unknown(gs: _GState) -> bool:
    """The paint's colour cannot be worked out (a pattern, an unknown colour space or tint function)."""
    fill, stroke = gs.fill_lum is None, gs.stroke_lum is None
    mode = gs.render_mode
    if mode in (0, 4):
        return fill
    if mode in (1, 5):
        return stroke
    return fill and stroke


def _uprights(subpaths, closed: bool) -> tuple[tuple[float, float, float], ...]:
    """The upright straight pieces of a path, each (x, y0, y1); a filled or closed path also has its closing piece."""
    out = []
    for sub in subpaths:
        pts = list(sub) + ([sub[0]] if closed and len(sub) > 2 else [])
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            if abs(ax - bx) <= UPRIGHT_SLOP and abs(ay - by) >= UPRIGHT_MIN:
                out.append(((ax + bx) / 2, min(ay, by), max(ay, by)))
    return tuple(out)


def _kind(w: float, h: float, stroked: bool, n_points: int, pen: float) -> tuple[str | None, float]:
    if h <= THIN_MAX and w >= BAR_MIN_LENGTH:
        return "hbar", h
    if w <= THIN_MAX and h >= BAR_MIN_LENGTH:
        return "vbar", w
    if stroked and n_points >= 2 and max(w, h) <= SMALL_PATH_MAX:
        return ("bar" if n_points == 2 else "path"), pen
    if max(w, h) <= SMALL_PATH_MAX and min(w, h) > 0:
        return "shape", min(w, h)     # a letter or sign drawn as a shape: nothing can read it, but it is there
    return None, pen


def _bezier(p0, p1, p2, p3, steps: int = 8) -> list:
    """Points along a cubic curve after p0 (p0 itself is already in the path)."""
    out = []
    for k in range(1, steps + 1):
        t = k / steps
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def _union(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _intersect(clip, box):
    if clip is None:
        return box
    return (max(box[0], clip[0]), max(box[1], clip[1]), min(box[2], clip[2]), min(box[3], clip[3]))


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
    page_box = walker.out.mediabox
    try:
        page_box = _intersect(page_box, tuple(float(v) for v in page.cropbox))
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    walker.walk(content, resources, (), _GState(clip=page_box))
    out = walker.out
    for i in hiding.same_colour(walker.text_lum, {i: _centre(b) for i, b in enumerate(walker.ink_boxes) if b},
                                walker.fills):
        out.unsure.setdefault(i, "band")
    for x0, y0, x1, y1 in ink.note_boxes(page):  # a viewer draws notes on top of the page
        out.notes.append((x0, y0, x1, y1))
        for g in walker.out.glyphs:
            cx, cy = (g.bbox[0] + g.bbox[2]) / 2, (g.bbox[1] + g.bbox[3]) / 2
            if g.visible and x0 <= cx <= x1 and y0 <= cy <= y1:
                walker.out.unsure.setdefault(g.i, "note")
    _hang_roots(out)
    return out


def _hang_roots(page: PageContent) -> None:
    """TeX's root sign hangs down from its own baseline, so its box has to be moved from above the line of math to
    where the sign is drawn. It is one when the root's top line starts at the sign's right edge at the height of the
    sign's baseline, the marks under that line are tucked close to it, and nothing else stands on that baseline."""
    seen = [g for g in page.glyphs if g.visible and (g.ch or "\ufffd").strip()]
    for i, g in enumerate(page.glyphs):
        if g.ch != "\u221a" or g.tight or not g.visible:
            continue
        (x, y), s = g.origin, g.size
        tops = [ln.bbox for ln in page.lines if ln.visible and ln.kind == "hbar" and abs(ln.bbox[0] - g.bbox[2]) <= 0.15 * s
                and abs(ln.bbox[1] - y) <= 0.06 * s and ln.bbox[3] - ln.bbox[1] <= 0.1 * s]
        if len(tops) != 1:
            continue
        x1, near = tops[0][2], [h for h in seen if h.i != g.i and h.size > 0.6 * s]
        under = [h for h in near if tops[0][0] - 0.1 * s <= h.bbox[0] <= x1 and HANG[0] * s <= y - h.origin[1] <= HANG[1] * s]
        level = [h for h in near if h.ch != "\u221a" and abs(h.origin[1] - y) <= 0.1 * s and x - 2 * s <= h.bbox[2] and h.bbox[0] <= x1 + 2 * s]
        if under and not level:
            page.glyphs[i] = replace(g, bbox=(g.bbox[0], y - 0.96 * s, g.bbox[2], y + 0.04 * s), tight=True)


def _centre(b) -> tuple[float, float]:
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def read_pages(pdf_bytes: bytes, pages: list[int] | None = None) -> list[PageContent]:
    """Read glyphs and lines for the given 1-based pages (all pages if None)."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    numbers = pages or list(range(1, len(reader.pages) + 1))
    return [read_page(reader, reader.pages[n - 1], n) for n in numbers]
