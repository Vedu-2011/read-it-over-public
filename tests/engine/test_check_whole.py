"""Cases a fresh reviewer broke the engine with. The answer must be right or "can't tell", never wrong and "ok"."""
import io

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject

from engine.fix import fix
from engine.reader import read

from .pdfmaker import make_pdf
from .test_finder import FONTS


def page(*parts) -> list[dict]:
    """parts: (x, y, size, text) or a raw drawing string."""
    out = []
    for p in parts:
        out.append(p if isinstance(p, str) else f"BT /F1 {p[2]} Tf {p[0]} {p[1]} Td ({p[3]}) Tj ET")
    return read(make_pdf("\n".join(out).encode("cp1252"), FONTS))


def said_ok(regions: list[dict]) -> list[str]:
    return [r["speech"] for r in regions if r["status"] == "ok"]


@pytest.mark.parametrize("parts", [
    [(72, 700, 12, "What is 25% of 80 = 20?")],
    [(72, 700, 12, "1:2 = 3:6")],
    [(72, 700, 12, "x^2 + 1 = 5")],
    [(72, 700, 12, "Solve x + 5 > = 7")],
    [(72, 700, 12, "Find |x - 3| = 7 now.")],
    [(72, 700, 12, "m = 12 cm + 3 cm")],
    [(72, 700, 12, "45"), (84, 704.5, 7, "o"), (91, 700, 12, "+ 30 = x")],
    [(72, 700, 12, "log"), (90, 697, 7, "2"), (96, 700, 12, "8 = 3")],
    [(72, 700, 12, "A = "), "96 700 m 96 708 l 103 708 l 103 700 l f", (106, 700, 12, "r + 2 = 9")],
    [(72, 700, 12, "4 = 5"), "83 698 m 91 712 l S"],
], ids=["percent of", "ratio", "typed power", "split sign", "absolute value", "units", "degree letter", "log base",
        "drawn letter", "crossed out"])
def test_half_an_expression_is_never_read_as_a_whole_one(parts):
    assert said_ok(page(*parts)) == []


def test_typed_fractions_stay_together():
    assert said_ok(page((72, 700, 12, "Add 1/2 + 1/4 = 3/4"))) == [
        "one divided by two plus one divided by four equals three divided by four"]


def test_large_raised_power_is_a_power():
    assert said_ok(page((72, 700, 12, "y = 5"), (102, 705, 10.5, "n"))) == ["y equals five to the power of n"]


def test_plain_equation_beside_a_word_is_still_read():
    assert said_ok(page((72, 700, 12, "The equation y = 3x + 2 represents the line."))) == [
        "y equals three x plus two"]


def test_text_painted_fully_transparent_is_not_read():
    reader = PdfReader(io.BytesIO(make_pdf(b"/G0 gs BT /F1 12 Tf 72 700 Td (3 + 4 = 7) Tj ET", FONTS)))
    state = DictionaryObject({NameObject("/ca"): FloatObject(0)})
    writer = PdfWriter(clone_from=reader)
    writer.pages[0]["/Resources"][NameObject("/ExtGState")] = DictionaryObject({NameObject("/G0"): state})
    out = io.BytesIO()
    writer.write(out)
    assert read(out.getvalue()) == []


def test_a_page_that_is_only_a_picture_is_reported():
    reader = PdfReader(io.BytesIO(make_pdf(b"q 500 0 0 600 50 90 cm /Im0 Do Q", FONTS)))
    writer = PdfWriter(clone_from=reader)
    picture = DecodedStreamObject()
    picture.set_data(b"\x80")
    picture.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                    NameObject("/Width"): NumberObject(1), NameObject("/Height"): NumberObject(1),
                    NameObject("/ColorSpace"): NameObject("/DeviceGray"), NameObject("/BitsPerComponent"): NumberObject(8)})
    writer.pages[0]["/Resources"][NameObject("/XObject")] = DictionaryObject(
        {NameObject("/Im0"): writer._add_object(picture)})
    out = io.BytesIO()
    writer.write(out)
    assert fix(out.getvalue(), read(out.getvalue()))[1]["pages_picture_only"] == [1]
    plain = make_pdf(b"BT /F1 12 Tf 72 700 Td (Hello) Tj ET", FONTS)
    assert fix(plain, read(plain))[1]["pages_picture_only"] == []
