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
    [(72, 700, 12, "Solve x + 5 > = 7")],
    [(72, 700, 12, "45"), (84, 704.5, 7, "o"), (91, 700, 12, "+ 30 = x")],
    [(72, 700, 12, "log"), (90, 697, 7, "2"), (96, 700, 12, "8 = 3")],
    [(72, 700, 12, "A = "), "96 700 m 96 708 l 103 708 l 103 700 l f", (106, 700, 12, "r + 2 = 9")],
    [(72, 700, 12, "4 = 5"), "83 698 m 91 712 l S"],
], ids=["split sign", "degree letter", "log base", "drawn letter", "crossed out"])
def test_half_an_expression_is_never_read_as_a_whole_one(parts):
    assert said_ok(page(*parts)) == []


# Job 040 step 2: each of these is said the way a teacher says it, or the engine says it can't tell.
@pytest.mark.parametrize("text, spoken", [
    ("Find |x - 3| = 7 now.", "absolute value of x minus three end absolute value equals seven"),
    ("|x| + |y| = 4", "absolute value of x end absolute value plus absolute value of y end absolute value equals four"),
    ("2|x| = 6", "two absolute value of x end absolute value equals six"),
    ("5! = 120", "five factorial equals one hundred twenty"),
    ("n! + 1 = 7", "n factorial plus one equals seven"),
    ("1:2 = 3:6", "one to two equals three to six"),
    ("What is 25% of 80 = 20?", "twenty five percent of eighty equals twenty"),
    ("x + 45\u00b0 = 90\u00b0", "x plus forty five degrees equals ninety degrees"),
    ("m = 12 cm + 3 cm", "m equals twelve centimeters plus three centimeters"),
    ("1 cm = 10 mm", "one centimeter equals ten millimeters"),
    ("x^2 + 1 = 5", "x squared plus one equals five"),
    ("2^3 = 8", "two cubed equals eight"),
    ("y = 10^-3", "y equals ten to the power of minus three end power"),
], ids=["absolute value", "two absolute values", "number times absolute value", "factorial", "letter factorial",
        "ratio", "percent of", "degrees", "units", "one unit", "typed power", "typed cube", "typed negative power"])
def test_new_notation_is_said_like_a_teacher(text, spoken):
    assert said_ok(page((72, 700, 12, text))) == [spoken]


@pytest.mark.parametrize("text", [
    "x!=3 + y",            # a typed "not equal", not a factorial
    "5!=120",
    "That is 5!",          # an exclamation mark
    "at 3:45 = x",         # could be a time of day
    "x^2y = 4",            # x to the 2y, or x squared times y?
    "||x| - 1| = 2",       # bars inside bars
    "|a|b|c| = 1",
    "3 | 12 = t",          # one bar alone is "divides", not absolute value
    "12 c m = 4",          # a unit split into two letters
], ids=["not equal", "not equal with numbers", "exclamation", "time", "caret then letter", "nested bars",
        "three bars", "one bar", "split unit"])
def test_new_notation_that_could_mean_two_things_is_cant_tell(text):
    assert said_ok(page((72, 700, 12, text))) == []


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


# Job 040 step 3: points and lone inequalities as answer choices.
@pytest.mark.parametrize("parts, spoken", [
    ([(72, 700, 12, "A"), (90, 700, 12, "(-4, 8)")], ["open parenthesis minus four comma eight close parenthesis"]),
    ([(72, 700, 12, "A"), (90, 700, 12, "(\u20134, 8)")], ["open parenthesis minus four comma eight close parenthesis"]),
    ([(72, 700, 12, "C"), (90, 700, 12, "(0, 0)")], ["open parenthesis zero comma zero close parenthesis"]),
    ([(72, 700, 12, "C"), (90, 700, 12, "(2.5, -1)")],
     ["open parenthesis two point five comma minus one close parenthesis"]),
    ([(72, 700, 12, "Choose (3,4) now.")], ["open parenthesis three comma four close parenthesis"]),
    ([(72, 700, 12, "Plot (3, 4) and (5, 6).")],
     ["open parenthesis three comma four close parenthesis", "open parenthesis five comma six close parenthesis"]),
    ([(72, 700, 12, "B"), (90, 700, 12, "x > 2")], ["x is greater than two"]),
    ([(72, 700, 12, "B"), (90, 700, 12, "x < -3")], ["x is less than minus three"]),
    ([(72, 700, 12, "B"), (90, 700, 12, "x >= 2")], ["x is greater than or equal to two"]),
    ([(72, 700, 12, "D"), (90, 700, 12, "y <= 4")], ["y is less than or equal to four"]),
], ids=["point", "point with dash", "origin", "decimal point", "no space", "two points", "greater", "less",
        "typed at least", "typed at most"])
def test_points_and_lone_inequalities_are_read(parts, spoken):
    assert said_ok(page(*parts)) == spoken


@pytest.mark.parametrize("text", [
    "Cost (1,800) total.",      # a number with a thousands comma
    "Choose (1,000) now.",
    "Set (1, 2, 3) here.",      # three numbers is not a point
    "See (Page 2, 3).",
    "Range (3\u20135, 8) is.",  # a range inside
    "Time (10:30, 4)",
    "Solve x > = 7 now.",       # two signs with a space: not one typed sign
], ids=["thousands", "thousand", "three numbers", "words inside", "range", "time", "split sign"])
def test_things_that_only_look_like_points_are_not_read(text):
    assert said_ok(page((72, 700, 12, text))) == []


def test_a_tick_label_beside_a_point_is_not_its_power():
    """ma2022g10 page 37: the axis's 5 sits up and to the right of the label (0, 4)."""
    regions = page((72, 700, 12, "(0, 4)"), (109, 705, 8, "5"))
    assert [r["status"] for r in regions if "power" in r["speech"]] == ["cant_tell"]
    assert any("label beside it" in p for r in regions for p in r["problems"])
