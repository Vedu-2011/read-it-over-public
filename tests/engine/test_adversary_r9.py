"""Job 060, reviewer round 9: every page here once gave a wrong reading with status ok. Most are "can't tell" now; a few are read right.
The browser-made pages of that round are rebuilt here from the places their marks had."""
import pytest

from engine import reader

from .pdfmaker import make_pdf, type0_font
from .test_adversary import HF
from .test_adversary_ink import speeches
from .test_adversary_r6 import bar, line, ok, said, t, width

SIGNS = "\u2715\u00bd\u221b\u00a3\u2229\u2a7d\u2218\u2212\u2192\u2716\u25b3\u2b1c\u20ac\u222b\u2211\u2022\u25ba"
CODES = {ch: 65 + k for k, ch in enumerate(SIGNS)}


def signs(*parts, x: float = 72, y: float = 640) -> list[tuple[str, str]]:
    """A line of Helvetica text where the marks in SIGNS come from a second font that names them."""
    fonts = dict(HF, **{"/Z": lambda w: type0_font(w, {c: ch for ch, c in CODES.items()}, 700)})
    out = ""
    for ch in "".join(parts):
        if ch in CODES:
            out += f"BT /Z 12 Tf {x:.2f} {y} Td <{CODES[ch]:04x}> Tj ET\n"
            x += 8.4
        else:
            out += t(ch, round(x, 2), y)
            x += width(ch)
    return speeches(make_pdf(out.encode("latin-1"), fonts))


def reasons(page: str) -> list[str]:
    return [str(why) for r in reader.read(make_pdf(page.encode("latin-1"), HF)) for why in r.get("problems") or []]


def sure(got: list[tuple[str, str]]) -> list[str]:
    return [s for status, s in got if status == "ok"]


@pytest.mark.parametrize("words", [
    "Pick five q + 84 now.", "The total is q + 84 all squared.", "The value is two (x + 3) now.",
    "The value x + 3 = 7 all doubled is big.",
])
def test_words_right_beside_the_math_that_change_it(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", [
    "5 \u2715 7 = 35", "5 \u2716 7 = 35", "2 \u00bd x = 10", "\u221b27 = 3", "\u00a327 = 3", "\u20ac27 = 3", "A \u2229 B = 3", "5 \u2a7d 7 = 35",
    "f \u2218 g = 5", "\u25b3 A = 45", "5 \u2b1c 6 = 11", "\u222b x = 5", "\u2211 n = 14", "x = 3 \u00bd", "7 = 35 \u2715 5",
])
def test_a_sign_nobody_knows_beside_the_math(words):
    assert sure(signs(words)) == []


@pytest.mark.parametrize("lead", ["\u2022 ", "\u25ba "])
def test_a_bullet_is_not_part_of_the_math(lead):
    assert sure(signs(lead + "x + 7 = 35")) == ["x plus seven equals thirty five"]


def test_lowered_marks_that_stand_together_are_one_index():
    small = lambda s, x: t(s, x, 636.8, 10)
    assert ok(t("x", 72) + small("1", 78) + small("2", 83.6) + t("= 5", 92.5)) == ["x sub twelve equals five"]
    assert ok(t("a", 72) + small("n", 78.7) + t("= a", 88) + small("n", 105.1) + small("-", 110.7) + small("1", 114) + t("+ 3", 123)) == \
        ["a sub n equals a sub n minus one end sub plus three"]


def test_long_division_is_no_fraction():
    typed = t("4", 72) + t(")", 79.7) + t("48", 86.7) + t("12", 86.7, 653.7) + bar(84.7, 650.2, 19.3)
    assert ok(typed) == []
    working = t("x - 1", 72) + t(")", 97.3) + t("x + 2x - 3", 104.3) + t("x + 3", 127.7, 652.5) + bar(101.3, 650.2, 55.7) + \
        t("x - 1", 104.3, 626) + bar(102.3, 622.5, 27.4) + t("3x", 104.3, 611)
    assert ok(working) == []


@pytest.mark.parametrize("low", [0, 2, -1])
def test_a_fraction_inside_a_fraction_is_never_read_alone(low):
    page = t("x + 1", 73.8, 646.3) + bar(72, 643.3, 30) + t("1", 83.7, 627.3 - low) + bar(81.7, 624.6 - low, 10.7) + t("2", 83.7, 612.8 - low) + \
        t("= 3", 106.3)
    assert "one half" not in ok(page)


def test_half_of_a_bigger_fraction_with_marks_i_do_not_read():
    over = t("1", 61.7, 720.8) + bar(60, 717.5, 9.5) + t("2", 61.7, 706.5) + bar(57, 702.8, 15) + t("|x|", 58.6, 692.3) + t("= 3", 75.3, 707.6)
    assert "one half equals three" not in ok(over)
    under = t("5 +", 57, 707.6) + t("|x|", 77.5, 720.8) + bar(75.7, 717, 15) + t("1", 80.4, 706.5) + bar(78.7, 703.2, 9.5) + t("2", 80.4, 692.3)
    assert "five plus one half" not in ok(under)


def test_a_fraction_with_an_underline_or_the_next_problem_below_is_still_read():
    assert "one half" in ok(line(("frac", "1", "2")) + line(("frac", "3", "4"), y=600))


@pytest.mark.parametrize("words", [
    "pp. 12-15", "Exercises 1-5", "2026-2027", "Date: 5-3-2026", "Topic 5-2", "Score 3-2", "800-555-1234", "5-10 cm", "5 - 10 minutes", "Module 7-3",
    "7-3 Reteaching",
])
def test_pages_years_dates_and_names_are_no_subtraction(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words,spoken", [
    ("12-5", "twelve minus five"), ("Simplify: 12-5", "twelve minus five"), ("Find 15 - 7", "fifteen minus seven"), ("3 - 8", "three minus eight"),
    ("9-4=5", "nine minus four equals five"), ("5-10=-5", "five minus ten equals minus five"),
])
def test_a_real_subtraction_is_still_read(words, spoken):
    assert ok(t(words)) == [spoken]


def test_of_and_the_letter_after_it_are_two_words():
    assert all("ofx" not in s for _, s in said(t("20% of x = 7")))


def test_the_first_row_of_a_column_of_sums():
    page = t("x + 3", 72.8, 730.5) + t("+ 2x + 1", 57, 716.3) + bar(57, 712.5, 40.5) + t("3x + 4", 66.8, 701.3)
    assert "x plus three" not in ok(page)


def test_the_base_of_a_logarithm_and_a_limit():
    assert ok(t("log", 57, 723) + t("2", 73, 717.8, 8.5) + t("(8) = 3", 78.9, 723)) == []
    assert ok(t("lim", 60, 723) + t("x", 57.2, 715.5, 8.5) + t("2", 74.9, 715.5, 8.5) + t("x + 1 = 3", 79.4, 723)) == []


def test_a_small_mark_before_a_minus():
    page = t("y", 56.8, 720) + t("1", 63.1, 714.8, 8.5) + t("-", 72.3, 720) + t("2", 79.7, 720) + t("3", 86.5, 725.3, 8.5) + t("= 7", 97.6, 720)
    assert not any(s.startswith(("minus", "negative")) for s in ok(page))


def test_a_tiny_fraction_under_a_fraction():
    page = t("1", 57.9, 725.3, 8.5) + bar(57.7, 723.8, 4.5) + t("1", 58.5, 720, 6) + bar(58.5, 718.5, 3) + t("2", 58.5, 714.8, 6) + t("= 2", 66.4, 722.3)
    assert "one over one equals two" not in ok(page)


def test_a_stacked_power_is_no_mixed_number():
    page = t("5", 57, 711.9) + t("4+7", 65.2, 722.3, 10) + bar(63, 718.5, 20.2) + t("3", 70.5, 709.5, 10) + t("+ b = 3", 86, 711.9)
    assert ok(page) == []


# --- the new checks must not doubt what is plainly fine

def test_an_equation_being_solved_is_no_column_of_sums():
    page = t("4x - 20 = -8", 72, 730) + t("+20", 87, 716) + t("+20", 124, 716) + bar(72, 712, 72) + t("4x = 12", 72, 700)
    assert not any("column" in why for why in reasons(page))


def test_a_fraction_with_a_minus_on_the_next_line_is_no_column_of_sums():
    page = t("2x + 9", 72, 730) + t("-1", 72, 712) + bar(71, 709, 14) + t("4", 75, 698)
    assert "two x plus nine" in ok(page)


def test_an_arrow_beside_an_equation():
    assert sure(signs("\u2192 x + 5 = 9")) == ["x plus five equals nine"]


@pytest.mark.parametrize("words", ["x + 5 = 9 \u2022", "x + 5 \u2022"])
def test_math_that_ends_on_a_sign(words):
    assert sure(signs(words)) == []
