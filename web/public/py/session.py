"""One open PDF, read a page at a time. Runs in the browser worker (web/public/engine-worker.js), around the
unchanged engine: each page is parsed once and kept, so reading page 12 does not parse pages 1 to 11 again and
writing the fixed PDF does not parse the file again."""
import io
import re
from dataclasses import replace

import engine.added
import engine.fix
import engine.glyphs
import engine.reader
from engine.drawings import unread_drawings
from engine.glyphs import PageContent, read_page, read_pages as _fresh_read_pages
from engine.glyphnames import GLYPH_NAMES
from pypdf import PdfReader
from pypdf._codecs.core_font_metrics import CORE_FONT_METRICS
from unread import unread_spots


NOT_SURE = "letters_not_sure"         # nobody can say which letters stand at a spot
_load_font = engine.glyphs.load_font
_STANDARD = {k: k for k in CORE_FONT_METRICS if "," not in k}


def _standard(name: str) -> str | None:
    """Which of the 14 standard fonts a font name stands for ("ArialMT", "Times New Roman,Bold"), as the page library has it."""
    name = "".join(name.lstrip("/").split()).replace(",", "-").replace("_", "-")
    if name in _STANDARD:
        return name
    for family, plain in (("Arial", "Helvetica"), ("Helvetica", "Helvetica"), ("CourierNew", "Courier"), ("Courier", "Courier"),
                          ("TimesNewRoman", "Times"), ("Times", "Times"), ("Symbol", "Symbol")):
        rest = name[len(family):]
        if name.startswith(family) and re.fullmatch(r"(PS)?(MT)?(-?(Bold)?(Italic|Oblique)?(MT)?)?", rest):
            if plain == "Symbol":
                return plain
            bold, slanted = "Bold" in rest, "Italic" in rest or "Oblique" in rest
            style = ("Bold" if bold else "") + (("Italic" if plain == "Times" else "Oblique") if slanted else "")
            return f"{plain}-{style}" if style else ("Times-Roman" if plain == "Times" else plain)
    return None


def _with_widths(font, font_obj, unknown: set):
    """The engine's font, with the letter widths a viewer uses when the file gives none. unknown gets the names it can't help."""
    listed = font_obj.get("/Widths") is not None
    if font.kind == "Type0" and str(font_obj.get("/Encoding", "")) not in ("/Identity-H", "/Identity-V"):
        unknown.add(font.name)            # its own way to cut the text into letters, which the engine does not follow
        return font
    if font.kind in ("Type0", "Type3") or listed and font_obj.get("/FontDescriptor") is not None:
        return font
    name = _standard(str(font_obj.get("/BaseFont", "")))
    if name is None:
        if not listed:
            unknown.add(font.name)
        return font
    rest = 0.6 if name.startswith("Courier") else 0.0
    if listed:
        return replace(font, default_width=rest) if rest else font
    of = CORE_FONT_METRICS[name].character_widths
    wide = {}
    for code, glyph in font.encoding.items():
        ch = GLYPH_NAMES.get(glyph)
        ch = {"\u00a0": " ", "\u00ad": "-"}.get(ch, ch)
        if ch in of:
            wide[code] = of[ch] / 1000
    return replace(font, widths=wide, default_width=rest)


def _read_with(load, reader, n: int) -> PageContent:
    """The engine's own page reader, with load() standing in for the function that gives it a font."""
    engine.glyphs.load_font = load
    try:
        return read_page(reader, reader.pages[n - 1], n)
    finally:
        engine.glyphs.load_font = _load_font


def _sets_a_font_apart(resources, seen: set, deep: int = 0) -> bool:
    """Does a graphics state here choose a font? The engine does not follow that, so its letters may stand elsewhere."""
    resources = resources.get_object() if resources is not None else None
    if not hasattr(resources, "get") or id(resources) in seen or deep > 8:
        return False
    seen.add(id(resources))
    states, drawn = (resources.get(key) for key in ("/ExtGState", "/XObject"))
    states, drawn = (d.get_object() if d is not None else None for d in (states, drawn))
    if hasattr(states, "values") and any("/Font" in (v.get_object() or {}) for v in states.values()):
        return True
    return hasattr(drawn, "values") and any(
        _sets_a_font_apart(x.get("/Resources"), seen, deep + 1) for x in (v.get_object() for v in drawn.values())
        if hasattr(x, "get") and x.get("/Subtype") == "/Form")


def _across(boxes) -> list[float]:
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def in_place(reading: dict, page: PageContent, real: PageContent) -> dict:
    """The reading with its box and its marks where a viewer prints them. A drawn line (a fraction bar) never moves."""
    marks = [g["i"] for g in reading["glyphs"]]
    if not marks:
        return reading
    was, now = _across([page.glyphs[i].bbox for i in marks]), _across([real.glyphs[i].bbox for i in marks])
    if all(abs(a - b) < 0.05 for a, b in zip(was, now)) and all(
            abs(a - b) < 0.05 for i in marks for a, b in zip(page.glyphs[i].bbox, real.glyphs[i].bbox)):
        return reading
    box = list(reading["bbox"])
    for k in (0, 1):                      # an edge past the letters' own is a drawn line's
        box[k] = min(box[k], now[k]) if box[k] < was[k] - 0.5 else now[k] + box[k] - was[k]
        box[k + 2] = max(box[k + 2], now[k + 2]) if box[k + 2] > was[k + 2] + 0.5 else now[k + 2] + box[k + 2] - was[k + 2]
    return {**reading, "bbox": [round(v, 2) for v in box], "glyphs": [real.glyphs[i].to_contract() for i in marks]}


class Session:
    def __init__(self, data: bytes, name: str = "", skip=()):
        """skip: 1-based pages that stopped the reader before. They are never parsed again and never changed."""
        self.data = data
        self.name = name
        self.reader = PdfReader(io.BytesIO(data))
        self.count = len(self.reader.pages)
        self.skip = set(skip)
        self.contents: dict[int, PageContent] = {}
        self.loose: set[int] = set()          # pages with a font that does not say how wide its letters are
        self.true: dict[int, tuple] = {}      # those pages with every letter where a viewer prints it, and the letters nobody can place
        self.given: dict[str, dict] = {}      # readings whose box was moved for the page, as the engine gave them

    def content(self, n: int) -> PageContent:
        if n not in self.contents:
            if n in self.skip:
                # broken > 0 is the engine's own mark for "do not trust and do not rewrite this page"
                self.contents[n] = PageContent(page=n, mediabox=(0.0, 0.0, 0.0, 0.0), broken=1)
            else:
                loose: set[str] = set()

                def load(resource, font_obj):
                    font = _load_font(resource, font_obj)
                    if _with_widths(font, font_obj, loose) is not font:
                        loose.add(font.name)
                    return font

                self.contents[n] = _read_with(load, self.reader, n)
                if loose or self._apart(n):
                    self.loose.add(n)
        return self.contents[n]

    def _apart(self, n: int) -> bool:
        try:
            return _sets_a_font_apart(self.reader.pages[n - 1].get("/Resources"), set())
        except Exception:  # noqa: BLE001 (a resource list nobody can walk: then nobody knows)
            return True

    def measured(self, n: int) -> tuple:
        """(the page with its letters where a viewer prints them, the letters whose place nobody knows).

        Helvetica, Times, Courier and Symbol may come without a list of letter widths. The engine then counts half an em for
        each letter, which is enough to read by, but its boxes drift along a line. So the page is walked once more with the
        real widths, and only the boxes are taken from that."""
        page = self.content(n)
        if n not in self.loose:
            return page, []
        if n not in self.true:
            unknown: set[str] = set()
            real = None
            try:
                real = _read_with(lambda name, font: _with_widths(_load_font(name, font), font, unknown), self.reader, n)
            except Exception as err:  # noqa: BLE001 (the reading itself is fine)
                print("Could not find where the marks stand on page", n, repr(err))
            if real is None or self._apart(n) or [(g.code, g.op) for g in real.glyphs] != [(g.code, g.op) for g in page.glyphs]:
                self.true[n] = page, list(page.glyphs)
            else:
                self.true[n] = real, [g for g in real.glyphs if g.font in unknown]
                page.__dict__["added_measured"] = real      # engine/added.py looks for the marks in a drawn box on this one
        return self.true[n]

    def _unsure(self, n: int, box) -> bool:
        """Can nobody say which letters stand in this box? Then no words go on any of them."""
        blind = self.measured(n)[1]
        return any(self._shares_a_line(g, {"bbox": (0, min(box[1], box[3]), 0, max(box[1], box[3]))}) for g in blind)

    def read(self, n: int, style: str = "teacher") -> dict:
        """The readings of one page, plus the plain facts the player shows about it."""
        try:
            readings = engine.read(self.data, doc=self.name, pages=[n], fraction_style=style)
        except Exception:
            self.skip.add(n)
            self.contents.pop(n, None)
            raise
        facts = self.facts(n, readings)
        placed, facts["lost"] = self.place(n, readings)
        return {"readings": placed, "facts": facts}

    def place(self, n: int, readings: list) -> tuple[list, list]:
        """(the readings with their boxes where a viewer prints them, the ids of those whose place nobody knows).
        The engine gets its own boxes back in fix() and look()."""
        page = self.content(n)
        if not readings or n not in self.loose:
            return readings, []
        real, blind = self.measured(n)
        out, lost = [], []
        for r in readings:
            moved = in_place(r, page, real)
            if moved is not r:
                self.given[r["id"]] = {"bbox": r["bbox"], "glyphs": r["glyphs"]}
            if any(self._shares_a_line(g, moved) for g in blind):
                lost.append(r["id"])
            out.append(moved)
        return out, lost

    @staticmethod
    def _shares_a_line(g, reading: dict) -> bool:
        return g.bbox[1] < reading["bbox"][3] and g.bbox[3] > reading["bbox"][1]

    def _as_given(self, readings: list) -> list:
        return [{**r, **self.given[r["id"]]} if r["id"] in self.given else r for r in readings]

    def facts(self, n: int, readings: list) -> dict:
        page = self.content(n)
        visible = any(g.visible for g in page.glyphs)
        # the same two tests engine/fix.py uses, so the page says early what the report will say at the end
        tagged = "/StructParents" in self.reader.pages[n - 1] or any(g.mcid is not None for g in page.glyphs)
        painted = bool(page.images or page.drawn or page.lines)
        drawings = [] if tagged or page.broken else unread_drawings(page, readings)
        return {"picture": not visible and painted, "blank": not visible and not painted, "tagged": tagged,
                "broken": bool(page.broken), "drawings": drawings,
                "unread": self.unread(n, readings, None if tagged else drawings)}

    def unread(self, n: int, readings: list, drawings) -> list:
        """Spots with no letters in them (unread.py). It is a second look: if it stops, the page is read all the same."""
        try:
            return unread_spots(self.content(n), self.reader.pages[n - 1], readings, drawings)
        except Exception as err:  # noqa: BLE001
            print("Could not look for drawn math on page", n, repr(err))
            return []

    def look(self, n: int, box, readings: list, answers: dict, added: list, style: str = "teacher") -> dict:
        """What is under a box the teacher put on page n (engine/added.py), and where those marks stand, so the page can check."""
        if self._unsure(n, box):
            return {"kind": "nothing", "bbox": None, "why": NOT_SURE, "taken": [], "replaces": [], "text": "", "guess": None,
                    "parts": [], "whole": None, "left": [], "holds": {"glyphs": [-1], "lines": [], "groups": []}, "marks": []}
        out = engine.added.look(self.content(n), self.reader.pages[n - 1], self.reader, box, self._as_given(readings), answers, added, style)
        page = self.content(n)
        glyphs = page.__dict__.get("added_measured", None) or page
        return {**out, "marks": [glyphs.glyphs[i].to_contract() for i in out["holds"]["glyphs"]]}

    def phrase(self, kind: str, parts: list, style: str = "teacher") -> str:
        return engine.added.phrase(kind, parts, style)

    def fix(self, readings: list, answers: dict, skip=(), added=()):
        """skip: every page the teacher was told I did not read, so none of them is changed.
        added: the math the teacher pointed at and put into words."""
        for n in set(skip) - self.skip:
            self.skip.add(n)
            self.contents.pop(n, None)
        # words for a spot whose letters nobody can place stay out of the PDF: they are in the web copy
        apart = [p for p in added if -1 in ((p.get("holds") or {}).get("glyphs") or [])
                 or 1 <= p["page"] <= self.count and p["page"] not in self.skip and self._unsure(p["page"], p["box"])]
        out, report = engine.fix.fix(self.data, self._as_given(readings), answers, [p for p in added if p not in apart])
        if apart:
            report["added_skipped"] = report.get("added_skipped", []) + [{"id": p["id"], "why": NOT_SURE} for p in apart]
        return out, report


_open: Session | None = None


def _read_pages(pdf_bytes: bytes, pages=None):
    """Stands in for engine.glyphs.read_pages inside read() and fix(): the open file's pages come from the session."""
    if _open is None or pdf_bytes is not _open.data:
        return _fresh_read_pages(pdf_bytes, pages)
    return [_open.content(n) for n in (pages or range(1, _open.count + 1))]


engine.reader.read_pages = _read_pages
engine.fix.read_pages = _read_pages


def open_pdf(data: bytes, name: str = "", skip=()) -> Session:
    global _open
    _open = None      # let go of the last file before parsing the next one
    _open = Session(data, name, skip)
    return _open
