"""One open PDF, read a page at a time. Runs in the browser worker (web/public/engine-worker.js), around the
unchanged engine: each page is parsed once and kept, so reading page 12 does not parse pages 1 to 11 again and
writing the fixed PDF does not parse the file again."""
import io

import engine.added
import engine.fix
import engine.reader
from engine.drawings import unread_drawings
from engine.glyphs import PageContent, read_page, read_pages as _fresh_read_pages
from pypdf import PdfReader
from unread import unread_spots


def no_widths(pdf_page, most: int = 400) -> bool:
    """A font on the page does not list how wide its letters are (allowed for Helvetica, Times and their kin). The engine
    then counts half an em for each, so its boxes can drift along a line. When in doubt: True, and the page looks again."""
    try:
        todo, seen = [pdf_page.get("/Resources")], set()
        while todo:
            res = todo.pop()
            res = res.get_object() if res is not None else {}
            if id(res) in seen:
                continue
            seen.add(id(res))
            if len(seen) > most:
                return True
            for font in res["/Font"].get_object().values() if res.get("/Font") else ():
                font = font.get_object()
                if font.get("/Subtype") != "/Type0" and font.get("/Widths") is None:
                    return True
                if font.get("/Subtype") == "/Type3" and font.get("/Resources"):
                    todo.append(font.get("/Resources"))
            for form in res["/XObject"].get_object().values() if res.get("/XObject") else ():
                form = form.get_object()
                if form.get("/Subtype") == "/Form" and form.get("/Resources"):
                    todo.append(form.get("/Resources"))
        return False
    except Exception:  # noqa: BLE001
        return True


class Session:
    def __init__(self, data: bytes, name: str = "", skip=()):
        """skip: 1-based pages that stopped the reader before. They are never parsed again and never changed."""
        self.data = data
        self.name = name
        self.reader = PdfReader(io.BytesIO(data))
        self.count = len(self.reader.pages)
        self.skip = set(skip)
        self.contents: dict[int, PageContent] = {}

    def content(self, n: int) -> PageContent:
        if n not in self.contents:
            if n in self.skip:
                # broken > 0 is the engine's own mark for "do not trust and do not rewrite this page"
                self.contents[n] = PageContent(page=n, mediabox=(0.0, 0.0, 0.0, 0.0), broken=1)
            else:
                self.contents[n] = read_page(self.reader, self.reader.pages[n - 1], n)
        return self.contents[n]

    def read(self, n: int, style: str = "teacher") -> dict:
        """The readings of one page, plus the plain facts the player shows about it."""
        try:
            readings = engine.read(self.data, doc=self.name, pages=[n], fraction_style=style)
        except Exception:
            self.skip.add(n)
            self.contents.pop(n, None)
            raise
        return {"readings": readings, "facts": self.facts(n, readings)}

    def facts(self, n: int, readings: list) -> dict:
        page = self.content(n)
        visible = any(g.visible for g in page.glyphs)
        # the same two tests engine/fix.py uses, so the page says early what the report will say at the end
        tagged = "/StructParents" in self.reader.pages[n - 1] or any(g.mcid is not None for g in page.glyphs)
        painted = bool(page.images or page.drawn or page.lines)
        drawings = [] if tagged or page.broken else unread_drawings(page, readings)
        return {"picture": not visible and painted, "blank": not visible and not painted, "tagged": tagged,
                "broken": bool(page.broken), "drawings": drawings, "loose": no_widths(self.reader.pages[n - 1]),
                "unread": self.unread(n, readings, None if tagged else drawings)}

    def unread(self, n: int, readings: list, drawings) -> list:
        """Spots with no letters in them (unread.py). It is a second look: if it stops, the page is read all the same."""
        try:
            return unread_spots(self.content(n), self.reader.pages[n - 1], readings, drawings)
        except Exception as err:  # noqa: BLE001
            print("Could not look for drawn math on page", n, repr(err))
            return []

    def look(self, n: int, box, readings: list, answers: dict, added: list, style: str = "teacher") -> dict:
        """What is under a box the teacher put on page n (engine/added.py)."""
        return engine.added.look(self.content(n), self.reader.pages[n - 1], self.reader, box, readings, answers, added, style)

    def phrase(self, kind: str, parts: list, style: str = "teacher") -> str:
        return engine.added.phrase(kind, parts, style)

    def fix(self, readings: list, answers: dict, skip=(), added=()):
        """skip: every page the teacher was told I did not read, so none of them is changed.
        added: the math the teacher pointed at and put into words."""
        for n in set(skip) - self.skip:
            self.skip.add(n)
            self.contents.pop(n, None)
        return engine.fix.fix(self.data, readings, answers, list(added))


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
