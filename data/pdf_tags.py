"""Connect PDF structure-tree text with the marked glyphs and drawing bounds."""

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO

from pdfminer.converter import PDFPageAggregator
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.pdftypes import dict_value, resolve1
from pdfminer.psparser import PSLiteral, literal_name
from pdfminer.utils import apply_matrix_pt
from pypdf import PdfReader
from pypdf.generic import ByteStringObject, decode_pdfdocencoding

Box = tuple[float, float, float, float]
Mark = tuple[int, int | None, int]


@dataclass
class TaggedText:
    role: str
    alt: str | None
    actual: str | None
    marks: set[Mark]
    page: int | None


def bounds(boxes) -> Box | None:
    boxes = list(boxes)
    if not boxes:
        return None
    return tuple(round(value, 3) for value in (
        min(b[0] for b in boxes), min(b[1] for b in boxes),
        max(b[2] for b in boxes), max(b[3] for b in boxes),
    ))


def object_id(obj):
    reference = getattr(obj, "indirect_reference", None) or obj
    return getattr(reference, "idnum", None)


def pdf_string(obj) -> str | None:
    if obj is None:
        return None
    obj = obj.get_object()
    if isinstance(obj, ByteStringObject):
        raw = bytes(obj)
        if raw.startswith((b"\xfe\xff", b"\xff\xfe")):
            return raw.decode("utf-16", errors="replace")
        if raw.startswith(b"\xef\xbb\xbf"):
            return raw.decode("utf-8-sig", errors="replace")
        try:
            return decode_pdfdocencoding(raw.rstrip(b"\0"))
        except UnicodeDecodeError:
            return raw.decode("ascii", errors="replace")
    return str(obj) if isinstance(obj, str) else None


def tagged_text(reader: PdfReader) -> list[TaggedText]:
    root = reader.root_object.get("/StructTreeRoot")
    if root is None:
        return []
    root = root.get_object()
    pages = {object_id(page): number for number, page in enumerate(reader.pages, 1)}
    roles = root.get("/RoleMap")
    roles = roles.get_object() if roles is not None else {}
    tags = []
    visited = set()

    def visit(raw, page=None):
        if raw is None:
            return set()
        node = raw.get_object()
        if isinstance(node, list):
            marks = set()
            for child in node:
                marks.update(visit(child, page))
            return marks
        if isinstance(node, int):
            return {(page, None, int(node))} if page else set()
        if not isinstance(node, dict):
            return set()
        if "/Pg" in node:
            page = pages.get(object_id(node.raw_get("/Pg")))
        if "/MCID" in node:
            stream = object_id(node.raw_get("/Stm")) if "/Stm" in node else None
            return {(page, stream, int(node["/MCID"]))} if page else set()
        if id(node) in visited:
            return set()
        visited.add(id(node))
        marks = visit(node.get("/K"), page)
        if "/Alt" in node or "/ActualText" in node:
            role = node.get("/S", "")
            tags.append(TaggedText(str(roles.get(role, role)), pdf_string(node.get("/Alt")),
                                   pdf_string(node.get("/ActualText")), marks, page))
        return marks

    visit(root.get("/K"))
    return tags


def native_box(box, ctm) -> Box:
    a, b, c, d, e, f = ctm
    determinant = a*d - b*c
    x0, y0, x1, y1 = box
    points = [((d*(x-e) - c*(y-f)) / determinant, (-b*(x-e) + a*(y-f)) / determinant)
              for x in (x0, x1) for y in (y0, y1)]
    return bounds((x, y, x, y) for x, y in points)


class MarkedGlyphs(PDFPageAggregator):
    def __init__(self, manager):
        super().__init__(manager)
        self.page_number = 0
        self.glyphs = defaultdict(list)
        self.marked_indices = defaultdict(list)
        self.drawings = defaultdict(list)
        self.lines = defaultdict(list)
        self.mark_stack = []
        self.stream = None
        self.page_matrix = None

    def begin_page(self, page, ctm):
        super().begin_page(page, ctm)
        self.page_number += 1
        self.mark_stack.clear()
        self.stream = None
        self.page_matrix = ctm

    def begin_tag(self, tag, props=None):
        props = resolve1(props)
        mcid = props.get("MCID") if isinstance(props, dict) else None
        self.mark_stack.append((self.page_number, self.stream, mcid) if isinstance(mcid, int) else None)

    def end_tag(self):
        if self.mark_stack:
            self.mark_stack.pop()

    def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
        advance = super().render_char(matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate)
        char = self.cur_item._objs[-1]
        page_glyphs = self.glyphs[self.page_number]
        glyph = {"i": len(page_glyphs), "ch": char.get_text(),
                 "bbox": native_box(char.bbox, self.page_matrix),
                 "size": round(char.size, 3), "font": str(char.fontname)}
        page_glyphs.append(glyph)
        for mark in filter(None, self.mark_stack):
            self.marked_indices[mark].append(glyph["i"])
        return advance

    def paint_path(self, graphicstate, stroke, fill, evenodd, path):
        points = [apply_matrix_pt(self.ctm, (seg[i], seg[i+1]))
                  for seg in path for i in range(1, len(seg), 2)]
        box = bounds((x, y, x, y) for x, y in points)
        if box is None:
            return
        box = native_box(box, self.page_matrix)
        for mark in filter(None, self.mark_stack):
            self.drawings[mark].append(box)
        if (stroke or fill) and box[2] - box[0] > 2 and box[3] - box[1] <= 2:
            self.lines[self.page_number].append(box)


class MarkedInterpreter(PDFPageInterpreter):
    def do_BDC(self, tag, props):
        if isinstance(props, PSLiteral):
            properties = dict_value(self.resources.get("Properties", {}))
            props = resolve1(properties.get(literal_name(props), {}))
        super().do_BDC(tag, props)

    def do_Do(self, name):
        ref = self.xobjmap.get(literal_name(name))
        device = self.device
        previous_stream = device.stream
        previous_stack = list(device.mark_stack)
        device.stream = getattr(ref, "objid", None)
        try:
            super().do_Do(name)
        finally:
            device.stream = previous_stream
            device.mark_stack = previous_stack
            device.set_ctm(self.ctm)


def marked_glyphs(pdf_bytes: bytes, pages: set[int] | None = None) -> MarkedGlyphs:
    """Glyphs and marked-content ids for every page, or only the given 1-based pages (much faster on big books)."""
    manager = PDFResourceManager()
    device = MarkedGlyphs(manager)
    interpreter = MarkedInterpreter(manager, device)
    for number, page in enumerate(PDFPage.get_pages(BytesIO(pdf_bytes)), 1):
        if pages is None or number in pages:
            device.page_number = number - 1  # begin_page adds one
            interpreter.process_page(page)
    return device


def glyphs_for_tag(tag: TaggedText, content: MarkedGlyphs) -> dict[int, list[dict]]:
    indices = defaultdict(set)
    for mark in tag.marks:
        indices[mark[0]].update(content.marked_indices.get(mark, ()))
    return {page: [content.glyphs[page][i] for i in sorted(keys)] for page, keys in indices.items() if keys}
