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
