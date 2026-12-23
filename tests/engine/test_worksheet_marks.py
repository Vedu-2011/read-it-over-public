"""Marks that real worksheets use and state tests rarely do: answer blanks, cube roots, a percent sign after a
fraction, short lists. The pages here are made up; the cases come from the practice worksheets (DEV-3)."""
import pytest

from engine.reader import read

from .pdfmaker import make_pdf, simple_font, type0_font
from .test_finder import FONTS

MARKS = {**FONTS, "/F2": lambda w: simple_font(w, width=550, differences=[33, "radical"]),
         "/F3": lambda w: type0_font(w, {1: "\u25a1"})}


def t(x: float, y: float, size: float, text: str, font: str = "F1") -> str:
    text = text.replace("(", "\\(").replace(")", "\\)")
    return f"BT /{font} {size} Tf {x} {y} Td ({text}) Tj ET"


def bar(x: float, y: float, w: float) -> str:
    return f"{x} {y} {w} 0.6 re f"


def said(*parts: str) -> list[tuple[str, str]]:
    return [(r["status"], r["speech"]) for r in read(make_pdf("\n".join(parts).encode("cp1252"), MARKS))]


ROOT = [t(100, 600, 12, "!", "F2"), bar(106.6, 609.5, 14), t(107.5, 600, 12, "27")]
FIVE_SEVENTHS = [t(100, 607, 12, "5"), bar(98, 604, 10), t(100, 593, 12, "7")]


@pytest.mark.parametrize("parts, spoken", [
    ([t(101, 606, 6, "3"), *ROOT], "cube root of twenty seven"),
    ([t(101, 606, 6, "3"), *ROOT, t(124, 600, 12, "= 3")], "cube root of twenty seven equals three"),
    ([t(88, 600, 12, "x"), t(94.2, 605, 7, "2"), *ROOT], "x squared square root of twenty seven"),
    ([t(93, 600, 12, "5"), *ROOT], "five square root of twenty seven"),
], ids=["cube root", "cube root in a line", "a power before the root stays a power", "a number before the root"])
def test_the_small_number_over_a_root_sign(parts, spoken):
    assert said(*parts) == [("ok", spoken)]


@pytest.mark.parametrize("parts, spoken", [
    ([t(72, 600, 12, "3 + ____ = 8")], "three plus blank equals eight"),
    ([t(72, 600, 12, "( ____ )"), t(120, 605, 7, "3"), t(126, 600, 12, "= 8")],
     "open parenthesis blank close parenthesis cubed equals eight"),
    ([t(72, 600, 12, "3 + "), "BT /F3 12 Tf 96 600 Td <0001> Tj ET", t(106, 600, 12, "= 8")], "three plus blank equals eight"),
], ids=["underscores", "blank in brackets", "empty box"])
def test_a_place_for_the_answer_is_said_blank(parts, spoken):
    assert said(*parts) == [("ok", spoken)]


@pytest.mark.parametrize("text", ["3 + 2__ = 8", "3 + __2 = 8", "3 + 2_ = 8", "x_1 + 2 = 8", "x + a_ = 8"])
def test_a_blank_that_touches_a_number_or_letter_is_never_ok(text):
    assert [s for s in said(t(72, 600, 12, text)) if s[0] == "ok"] == []


def test_a_form_to_fill_in_is_not_math():
    assert said(t(72, 600, 12, "Name: ______ Date: ______")) == []


def test_the_percent_sign_after_a_fraction_is_read():
    assert said(*FIVE_SEVENTHS, t(109, 600, 12, "% = 3")) == [("ok", "five sevenths percent equals three")]
    assert said(t(92, 600, 12, "2"), *FIVE_SEVENTHS, t(109, 600, 12, "% = 3")) == \
        [("ok", "two and five sevenths percent equals three")]


def test_two_answers_with_a_comma_between_them_stay_two():
    assert said(t(72, 600, 12, "r = 12, s = 2")) == [("ok", "r equals twelve"), ("ok", "s equals two")]


def test_a_number_on_top_is_a_column_sum_but_a_sentence_or_a_point_is_not():
    below = t(94, 600, 12, "+15 = 62")
    assert [s for s in said(t(100, 614, 12, "47"), below) if s[0] == "ok"] == []
    assert said(t(72, 614, 12, "with a denominator of 100"), t(188, 600, 12, "35 + 2 = 37")) == \
        [("ok", "thirty five plus two equals thirty seven")]
    assert ("ok", "x plus fifteen equals sixty two") in said(t(100, 614, 12, "(0, 30)"), t(94, 600, 12, "x + 15 = 62"))


# ---------------------------------------------------------------- roots and fractions
def sign(x: float, y: float, size: float = 24) -> str:
    return t(x, y, size, "!", "F2")


def fraction(x: float) -> list[str]:
    return [t(x + 2, 607, 12, "5"), bar(x, 604, 10), t(x + 2, 593, 12, "7")]


OVER_ALL = [sign(84, 592), bar(97.2, 619, 12), *fraction(98)]             # one root over the whole fraction
ROOT_FIVE = [sign(100, 607, 12), bar(106.6, 617, 7), t(107, 607, 12, "5")]


@pytest.mark.parametrize("parts, spoken", [
    (OVER_ALL, "square root of five sevenths end root"),
    ([t(84, 606, 6, "3"), *OVER_ALL, t(114, 600, 12, "= 2")], "cube root of five sevenths end root equals two"),
    ([*OVER_ALL, t(113, 600, 12, "+ 2")], "square root of five sevenths end root plus two"),
    ([*ROOT_FIVE, bar(98, 604, 18), t(104, 593, 12, "7")], "begin fraction square root of five over seven end fraction"),
    ([t(74, 607, 12, "2 +"), *ROOT_FIVE, bar(72, 604, 44), t(90, 593, 12, "7")],
     "begin fraction two plus square root of five over seven end fraction"),
    ([t(104, 607, 12, "7"), bar(98, 604, 18), sign(100, 591, 12), bar(106.6, 601, 7), t(107, 591, 12, "5")],
     "begin fraction seven over square root of five end fraction"),
    ([sign(72, 595, 16), bar(80.8, 611, 8), t(81.5, 599, 12, "3"), t(91, 600, 12, "+"), *fraction(100)],
     "square root of three plus five sevenths"),
], ids=["over a fraction", "cube root over a fraction", "then a sum", "only the top", "a sum on top", "only the bottom",
        "a big low sign is not the base of a power"])
def test_roots_and_fractions(parts, spoken):
    assert said(*parts) == [("ok", spoken)]


@pytest.mark.parametrize("parts", [
    [sign(84, 592), *fraction(98)],
    [sign(84, 592), *fraction(98), bar(97.2, 640, 12)],
    [sign(84, 592), bar(97.2, 619, 5), *fraction(98)],
    [sign(84, 592), bar(97.2, 619, 30), *fraction(98), t(113, 600, 12, "+ 2")],
], ids=["no line", "a line far above", "a line too short", "a line that ends inside the sum"])
def test_a_root_whose_reach_is_not_clear_is_never_ok(parts):
    assert [s for s in said(*parts) if s[0] == "ok"] == []


# ---------------------------------------------------------------- answer lines that are drawn
def answer(x: float, w: float = 44, y: float = 598.5) -> str:
    return bar(x, y, w)


@pytest.mark.parametrize("parts, spoken", [
    ([t(72, 600, 12, "3 + 4 ="), answer(118)], ["three plus four equals blank"]),
    ([t(72, 600, 12, "3 +"), answer(95, 30), t(130, 600, 12, "= 8")], ["three plus blank equals eight"]),
    ([answer(72, 30), t(106, 600, 12, "+"), answer(116, 30), t(150, 600, 12, "= 8")], ["blank plus blank equals eight"]),
    ([t(72, 600, 12, "Median ="), answer(130), t(180, 600, 12, "Range ="), answer(230)],
     ["median equals blank", "range equals blank"]),
    ([t(72, 600, 12, "Q"), t(78, 597, 7, "1"), t(84, 600, 12, "="), answer(94), t(140, 600, 12, "Median ="), answer(190)],
     ["q sub one equals blank", "median equals blank"]),
    ([*ROOT, t(124, 600, 12, "="), answer(134)], ["square root of twenty seven equals blank"]),
    ([*FIVE_SEVENTHS, t(112, 600, 12, "="), answer(122)], ["five sevenths equals blank"]),
    ([t(72, 600, 12, "3 + 4 ="), answer(118), t(125, 600, 12, "7")], ["three plus four equals seven"]),
    ([t(72, 600, 12, "x = 3"), bar(72, 598, 26)], ["x equals three"]),
], ids=["sum", "middle", "two in one sum", "names", "lowered number", "after a root", "after a fraction", "written on",
        "underlined answer"])
def test_a_drawn_answer_line_is_said_blank(parts, spoken):
    assert said(*parts) == [("ok", s) for s in spoken]


@pytest.mark.parametrize("parts", [
    [t(72, 600, 12, "6 +"), answer(94, 30), t(126, 600, 12, "x = 9")],
    [t(72, 600, 12, "6 ="), answer(94, 30), t(125, 605, 7, "2")],
    [t(72, 600, 12, "3 + 4 = $"), answer(127, 30)],
    [t(72, 600, 12, "3 + 4 ="), answer(118), t(162.5, 600, 12, "5")],
    [t(72, 600, 12, "3 + 4 ="), answer(118), t(164, 600, 12, "/ 7")],
    [t(72, 600, 12, "3 + 4 ="), answer(118, 14, 603)],
    [t(72, 600, 12, "3 + 4 ="), answer(118, 350)],
    [t(72, 600, 12, "3 + 4 ="), answer(118), answer(118, 44, 604)],
    [t(72, 600, 12, "3 ="), bar(100, 603.5, 14), t(104, 590, 12, "4")],
    [t(100, 614, 12, "47"), t(93, 600, 12, "+15"), bar(92, 596, 24)],
    [t(72, 600, 12, "so the area ="), answer(150)],
    [t(72, 600, 12, "Name:"), answer(110, 100)],
], ids=["blank times x", "a power on the blank", "an amount", "a digit touches it", "a slash after it", "a dash",
        "a table rule", "two rules", "a fraction with no top", "a column sum", "a sentence", "a form"])
def test_a_line_that_may_be_something_else_is_never_ok(parts):
    assert [s for s in said(*parts) if s[0] == "ok"] == []


def test_the_model_reader_does_not_break_on_a_drawn_answer_line():
    page = make_pdf("\n".join([t(72, 600, 12, "3 + 4 ="), answer(118)]).encode("cp1252"), MARKS)
    assert all(r["speech"] in (None, "three plus four equals blank") for r in read(page, mode="model") if r["status"] == "ok")


def test_half_of_a_fraction_is_never_ok():
    """The words under the line are not math, so no fraction is found; the top alone must not be read as the whole."""
    got = said(t(100, 607, 12, "x + 1"), bar(98, 604, 34), t(101, 593, 12, "total"))
    assert [s for s in got if s[0] == "ok"] == []


# ---------------------------------------------------------------- numbers with units, and words that are not units

@pytest.mark.parametrize("text, spoken", [
    ("6.5 m x 3 m = 19.5 m", "six point five meters multiplied by three meters equals nineteen point five meters"),
    ("3 - 4 cm + 2 cm = 1 cm", "three minus four centimeters plus two centimeters equals one centimeter"),
    ("4 cm + 2 cm = 6 cm x 3", "four centimeters plus two centimeters equals six centimeters multiplied by three"),
    ("4 cm + 2 cm = 6 cm / 2", "four centimeters plus two centimeters equals six centimeters divided by two"),
    ("y + 4 cm + 2 cm = 9 cm", "y plus four centimeters plus two centimeters equals nine centimeters"),
    ("6 meters x 3 meters = 18 meters", "six meters multiplied by three meters equals eighteen meters"),
    ("12 mm x 5 km/mm = 60 km", "twelve millimeters multiplied by five kilometers per millimeter equals sixty kilometers"),
    ("5 miles/hour x 8 hours = 40 miles", "five miles per hour multiplied by eight hours equals forty miles"),
    ("3 boys + 5 girls = 8", "three boys plus five girls equals eight"),
    ("6 meters / 144 mm = 2", "begin fraction six meters over one hundred forty four millimeters end fraction equals two"),
    ("so Time = 40 hours", "time equals forty hours"),
    ("Jet flight:  5 cm + 8 cm = 13 cm", "five centimeters plus eight centimeters equals thirteen centimeters"),
    ("1 ft = 12 inches", "one foot equals twelve inches"),
])
def test_numbers_with_units(text, spoken):
    assert said(t(72, 600, 12, text)) == [("ok", spoken)]


def test_times_that_does_not_carry_on():
    assert said(t(72, 600, 12, "88/0.4 = 220 times the daily dose")) == [("ok", "eighty eight over zero point four equals two hundred twenty")]


def test_a_stacked_fraction_with_units():
    parts = [t(60, 600, 12, "Time ="), t(110, 608, 12, "400 grams"), bar(108, 604, 80), t(110, 592, 12, "10 grams/hour")]
    assert said(*parts) == [("ok", "time equals begin fraction four hundred grams over ten grams per hour end fraction")]


@pytest.mark.parametrize("lines", [
    ["we know that 4 cm x", "60 = 240 cm in all"],
    ["we know that 4 cm x 60", "= 240 cm in all"],
    ["the map shows 4 cm x 3 cm +", "2 cm = 14 cm here"],
    ["half of 6 cm + 2 cm = 5 cm"],
    ["ratio of dogs to cats = 3 cats"],
    ["x 4 cm + 2 cm = 6 cm"],
    ["(4 cm + 2 cm) x 3 cm = 18 cm"],
    ["2 (4 cm + 2 cm) = 12 cm"],
    ["12: 4 cm + 2 cm = 6 cm"],
    ["1/2 of 4 cm + 2 cm = 4 cm"],
    ["10 minus 4 cm + 2 cm = 8 cm"],
    ["4 cm + 2 cm = 6 cm squared"],
    ["4 cm + 2 cm = 6 cm times 3"],
    ["8 miles / 2 hours = 4 miles per hour"],
    ["Total cost = 4 dollars + 2 dollars"],
])
def test_part_of_a_sum_with_units_is_never_ok(lines):
    got = said(*[t(72, 600 - 14 * k, 12, text) for k, text in enumerate(lines)])
    assert [s for s in got if s[0] == "ok"] == []


def test_a_root_sign_that_hangs_from_its_baseline():
    """TeX's root sign: its baseline is the top line of the root, so its plain box lies above the numbers."""
    parts = [t(80, 600, 12, "x +"), t(100, 607.6, 12, "!", "F2"), bar(106.6, 607.6, 14), t(107.5, 600, 12, "27"), t(124, 600, 12, "= 9")]
    assert said(*parts) == [("ok", "x plus square root of twenty seven end root equals nine")] or \
        said(*parts) == [("ok", "x plus square root of twenty seven equals nine")]


@pytest.mark.parametrize("parts", [
    [t(80, 600, 12, "3 +"), t(100, 600, 12, "!", "F2"), bar(106.6, 599.8, 30), t(80, 592, 12, "4 + 5 27")],
    [t(100, 607.6, 12, "!", "F2"), bar(106.6, 607.6, 14), t(107.5, 609, 12, "3"), t(107.5, 598, 12, "27")],
], ids=["a line to write on with text under it", "a fraction bar after a root sign"])
def test_a_line_at_the_foot_of_a_root_sign_is_not_its_top(parts):
    assert [s for s in said(*parts) if s[0] == "ok" and "root" in s[1]] == []


@pytest.mark.parametrize("parts, spoken", [
    ([t(72, 600, 12, "cost $20.50 - $3 = $17.50.")],
     "twenty point five zero dollars minus three dollars equals seventeen point five zero dollars"),
    ([t(72, 600, 12, "Evaluate 5B + 10A for B")], "five B plus ten A"),
    ([t(72, 600, 12, "(For example: 23 + 34 = 57)")], "twenty three plus thirty four equals fifty seven"),
    ([t(72, 614, 12, "(For example, we know"), t(72, 600, 12, "23 + 34 = 57).")], "twenty three plus thirty four equals fifty seven"),
    ([t(72, 612, 12, "a denominator of 100,"), t(150, 595, 12, "y ="), t(172, 602, 9, "12"), bar(171, 598.5, 12), t(174, 591, 9, "5"),
      t(184, 595, 12, "x")], "y equals twelve fifths x"),
], ids=["dollars at the start", "a capital after a number", "a bracket of the sentence", "one opened a line above",
        "a sentence over a fraction in a sum"])
def test_marks_beside_a_sum_that_can_be_placed(parts, spoken):
    got = said(*parts)
    assert got and got[0][0] == "ok" and got[0][1].lower() == spoken.lower()


@pytest.mark.parametrize("parts", [
    [t(72, 600, 12, "(For example: 23 + 34 = 57)2")],
    [t(72, 600, 12, "(the sum 23 + 34) x 2")],
    [t(72, 600, 12, "(the sum 23 + 34)"), t(174, 606, 7, "2")],
    [t(72, 600, 12, "2(each 23 + 34)")],
    [t(72, 600, 12, "(cm 23 + 34)")],
    [t(72, 600, 12, "(x + 23 + 34 = 57))")],
    [t(100, 612, 12, "47"), t(99, 602, 9, "12"), bar(98, 598.5, 12), t(101, 591, 9, "5")],
    [t(66, 612, 12, "Sum of 47"), t(99, 602, 9, "12"), bar(98, 598.5, 12), t(101, 591, 9, "5")],
    [t(100, 612, 12, "47"), t(80, 595, 12, "y ="), t(102, 602, 9, "12"), bar(101, 598.5, 12), t(104, 591, 9, "5")],
], ids=["a number behind", "times two behind", "a power behind", "a number in front", "a unit in front", "one too many",
        "a column", "a column with words", "a column beside a sign"])
def test_marks_beside_a_sum_that_carry_it_on_are_never_ok(parts):
    assert [s for s in said(*parts) if s[0] == "ok"] == []


def test_a_small_number_just_before_a_root_sign_is_no_power():
    """"2" and then a cube root whose small 3 stands in front of the sign: not "two cubed square root of 27"."""
    parts = [t(92, 600, 12, "2"), t(98.6, 605.2, 6, "3"), t(102, 600, 12, "!", "F2"), bar(108.6, 609.6, 14), t(109.5, 600, 12, "27"),
             t(126, 600, 12, "= 6")]
    assert [s for status, s in said(*parts) if status == "ok" and "cubed" in s] == []
