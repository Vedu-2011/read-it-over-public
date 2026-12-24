"""The trained finder: what it must find, what it must leave alone, and what it is not allowed to look at."""
from dataclasses import replace

import pytest

from engine.finder import PageTokens, find_math, tokens_of
from engine.fonts import _utf16
from engine.glyphs import read_pages
from engine.reader import read
from engine.rules import PageMath
from engine.speech import SpeechError, number_words

from .pdfmaker import make_pdf, simple_font

FONTS = {"/F1": lambda w: simple_font(w, width=500)}


def pdf(*lines: str) -> bytes:
    """Each string is one line of ordinary text, 40 points apart."""
    esc = lambda s: s.replace("(", r"\(").replace(")", r"\)")
    return make_pdf("\n".join(f"BT /F1 12 Tf 72 {700 - 40 * k} Td ({esc(s)}) Tj ET" for k, s in enumerate(lines))
                    .encode("cp1252"), FONTS)


def speeches(*lines: str) -> list[str]:
    return [r["speech"] for r in read(pdf(*lines)) if r["status"] == "ok"]


@pytest.mark.parametrize("line, words", [
    ("Solve 3x + 7 = 22 for x.", "three x plus seven equals twenty two"),
    ("What is the value of 12 + 5?", "twelve plus five"),
    ("A 8y + 14", "eight y plus fourteen"),
    ("The equation y = 2x + 1 is shown.", "y equals two x plus one"),
])
def test_one_line_math_inside_a_sentence(line, words):
    assert speeches(line) == [words]


@pytest.mark.parametrize("line", [
    "Ana has 12 apples. Ben has 7 more. How many in all?",
    "The store opens at 9:30 on May 12, 2026.",
    "Each ticket costs $12.50 for 9 students.",
    "Grade 3 Mathematics Page 12",
    "14. Which answer is correct?",
])
def test_ordinary_text_is_left_alone(line):
    assert read(pdf(line)) == []


def test_rules_alone_miss_one_line_math():
    assert find_math(read_pages(pdf("Solve 3x + 7 = 22 for x."))[0], "rules") == []


def test_finder_never_sees_tags_or_font_names():
    page = read_pages(pdf("Solve 3x + 7 = 22 for x.", "Ana has 12 apples."))[0]
    hidden = replace_all(page, font="hidden", mcid=7)
    for a, b in zip(PageTokens(PageMath(page)).features(), PageTokens(PageMath(hidden)).features()):
        assert (a == b).all()


def replace_all(page, **changes):
    out = read_pages(pdf("x"))[0]
    out.glyphs, out.lines = [replace(g, **changes) for g in page.glyphs], page.lines
    return out


def test_stored_order_does_not_matter():
    page = read_pages(pdf("Solve 3x + 7 = 22 for x."))[0]
    want = [t.text for t in tokens_of(PageMath(page))]
    page.glyphs = [replace(g, i=k) for k, g in enumerate(reversed(page.glyphs))]
    assert [t.text for t in tokens_of(PageMath(page))] == want


def test_two_numbers_with_a_comma_are_never_one_number():
    with pytest.raises(SpeechError):
        number_words("2,1")
    assert number_words("1,800") == "one thousand eight hundred"
    said = " ".join(speeches("The point is (2, -1) on the graph."))
    assert "twenty one" not in said and "two one" not in said


def test_letters_stored_with_their_halves_swapped():
    """New York's 2023 tests store the letter c as DC50 D835; the right order is D835 DC50."""
    assert _utf16(b"DC50D835") == "c"
    assert _utf16(b"D835DC50") == "c"
    assert _utf16(b"0078") == "x"


def test_unknown_finder_is_refused():
    with pytest.raises(ValueError):
        read(pdf("x"), finder="magic")


def test_minus_in_front_is_never_lost():
    assert speeches("A -2(3x + 1) = 9") == ["minus two open parenthesis three x plus one close parenthesis equals nine"]


def test_letters_side_by_side_are_said_apart():
    assert speeches("A = 2xy + 3 is shown.") == ["a equals two x y plus three"]


def raised(base: str, power: str) -> bytes:
    return make_pdf(f"BT /F1 12 Tf 72 700 Td ({base}) Tj /F1 7 Tf {6 * len(base)} 5 Td ({power}) Tj ET".encode(), FONTS)


def test_power_belongs_to_the_whole_number():
    assert [r["speech"] for r in read(raised("12", "2"))] == ["twelve squared"]


def dash_fraction_power(dash: str = "\u2014") -> bytes:
    """64 to the 1/3, with the small fraction's bar typed as a long dash (a real MCAS 2024 layout)."""
    return make_pdf(("BT /F1 12 Tf 72 700 Td (64) Tj ET BT /F1 7 Tf 85 707 Td (1) Tj ET "
                     f"BT /F1 7 Tf 85 702.5 Td ({dash}) Tj ET BT /F1 7 Tf 85 698 Td (3) Tj ET").encode("cp1252"), FONTS)


def test_dash_used_as_a_fraction_bar_in_a_power():
    assert [r["speech"] for r in read(dash_fraction_power())] == ["sixty four to the power of one third end power"]


def test_checker_refuses_a_region_with_a_piece_left_outside():
    from engine.check import check
    from engine.rules import RegionParser, _span
    page = read_pages(pdf("2+34"))[0]
    pm = PageMath(page)
    part = [0, 1, 2]                                  # the 4 is left out
    got = check(page, part, [], RegionParser(pm).parse(part, [], []), _span(pm.box, part))
    assert got.status == "cant_tell" and got.why == "glyph_unused"


def test_a_repeating_bar_is_not_ignored():
    """0.3 with a line over the 3 is one third. Reading it as "zero point three" would be wrong."""
    content = b"BT /F1 12 Tf 72 700 Td (y = 0.3) Tj ET 108.5 710 5 0.6 re f"
    assert [r["status"] for r in read(make_pdf(content, FONTS))] == ["cant_tell"]


@pytest.mark.parametrize("box", [(0, 0, 612, 792), (0, 0, 792, 612), (0, 0, 595, 842), (-50, 0, 742, 612)])
def test_position_is_a_share_of_the_page_width(box):
    page = read_pages(pdf("Solve 3x + 7 = 22 for x."))[0]
    page.mediabox = box
    pt = PageTokens(PageMath(page))
    for t, row in zip(pt.tokens, pt.features()[1]):
        assert row[-1] == pytest.approx(min((t.box.x0 - box[0]) / (box[2] - box[0]), 1.5))
