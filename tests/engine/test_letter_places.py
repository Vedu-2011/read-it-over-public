"""The site's own page reader (web/public/py/session.py): a box on a line with letters nobody can place is never tied to
letters, whichever way the page or the text is turned."""
import io
import sys
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "web" / "public" / "py"))
import session  # noqa: E402

N = NameObject
WORDS = b"BT /F1 12 Tf 60 460 Td (Till Bill fills it: 3 x 4 = 12 and 5 x 6 = 30) Tj /F2 12 Tf ( and 7 x 8 = 56) Tj ET\n" \
        b"BT /F2 12 Tf 60 400 Td (2 x 9 = 18) Tj ET\n"
TURNS = {"straight": (b"1 0 0 1 0 0 cm\n", 0), "page turned right": (b"0 1 -1 0 612 0 cm\n", 90), "page turned left": (b"0 -1 1 0 0 612 cm\n", 270),
         "upside down": (b"-1 0 0 -1 612 792 cm\n", 180), "slanted": (b".8 .6 -.6 .8 250 0 cm\n", 0)}


def _pdf(turn: str, unknown: str) -> bytes:
    w = PdfWriter()
    page = w.add_blank_page(612, 792)
    cm, angle = TURNS[turn]
    s = StreamObject()
    s.set_data(b"q " + cm + WORDS + b"Q")
    page[N("/Contents")] = w._add_object(s)
    if angle:
        page[N("/Rotate")] = NumberObject(angle)
    fonts = {N(k): w._add_object(DictionaryObject({N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N(base)}))
             for k, base in (("/F1", unknown), ("/F2", "/Helvetica"))}
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject(fonts)})
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def _looks(s, letters) -> list:
    boxes = [s.content(1).glyphs[i].bbox for i in letters]
    around = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
    return s.look(1, around, [], {}, [])


@pytest.mark.parametrize("turn", TURNS)
def test_a_box_on_a_line_with_unplaced_letters_holds_no_letters(turn):
    s = session.open_pdf(_pdf(turn, "/MadeUpSans"))
    text = "".join(g.ch for g in s.content(1).glyphs)
    for math in ("3 x 4 = 12", "5 x 6 = 30", "7 x 8 = 56"):      # the last one is in Helvetica, but it starts where the others end
        found = _looks(s, range(text.index(math), text.index(math) + len(math)))
        assert found["why"] == session.NOT_SURE and found["holds"]["glyphs"] == [-1], (turn, math)


@pytest.mark.parametrize("turn", [t for t in TURNS if t != "slanted"])
def test_a_line_of_its_own_is_still_found(turn):
    s = session.open_pdf(_pdf(turn, "/MadeUpSans"))
    text = "".join(g.ch for g in s.content(1).glyphs)
    found = _looks(s, range(text.index("2 x 9"), len(text)))
    assert (found["kind"], found["text"].replace(" ", "")) == ("marks", "2x9=18"), turn


@pytest.mark.parametrize("turn", TURNS)
def test_known_letters_are_found_whichever_way_they_run(turn):
    s = session.open_pdf(_pdf(turn, "/Helvetica"))
    text = "".join(g.ch for g in s.content(1).glyphs)
    found = _looks(s, range(text.index("5 x 6"), text.index("5 x 6") + 10))
    assert found["kind"] == "marks" and "5x6=30" in found["text"].replace(" ", ""), turn


def _with_power(left: float, up: float) -> dict:
    """8 + 5 = 13 with a small 2 at its end, `left` points back over the 3 and `up` points up."""
    w = PdfWriter()
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    end = 60 + 12 * 4 * .556 + 12 * 4 * .278 + 12 * 2 * .584      # where "8 + 5 = 13" ends in 12 pt Helvetica
    s.set_data(f"BT /F1 12 Tf 60 400 Td (8 + 5 = 13) Tj ET BT /F1 7 Tf {end - left} {400 + up} Td (2) Tj ET".encode())
    page[N("/Contents")] = w._add_object(s)
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject({N("/F1"): w._add_object(DictionaryObject(
        {N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N("/Helvetica")}))})})
    out = io.BytesIO()
    w.write(out)
    return session.open_pdf(out.getvalue()).read(1)["readings"][0]


@pytest.mark.parametrize("left", [1.7, 2, 2.5, 3])
@pytest.mark.parametrize("up", [4, 5, 5.5, 6, 6.5])
def test_a_power_printed_over_the_last_digit_is_never_dropped_in_silence(left, up):
    found = _with_power(left, up)
    assert found["status"] == "cant_tell" or "squared" in found["speech"], found


def test_a_power_beside_the_last_digit_is_read_as_before():
    assert "squared" in _with_power(0, 5)["speech"]
