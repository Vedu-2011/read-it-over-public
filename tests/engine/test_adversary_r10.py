"""Job 060, reviewer round 10: every page here once gave a wrong reading with status ok; now the reader says "can't tell".
The browser-made pages of that round are rebuilt from the places their marks had. The last tests keep good readings alive."""
import pytest

from .test_adversary_r6 import bar, ok, t, width
from .test_adversary_r9 import signs, sure


def rows(*lines: str) -> str:
    return "".join(t(s, 72, 655 - 15 * k) for k, s in enumerate(lines))


def spread(s: str, gap: float, x: float = 72) -> str:
    """Each mark on its own, this much (em) apart: some fonts tell only where the ink is."""
    out = ""
    for ch in s:
        out += t(ch, round(x, 2)) if ch != " " else ""
        x += width(ch) + gap * 12
    return out


@pytest.mark.parametrize("lines", [
    ("they said the value is n + 5", "- 3 here. We can check it."),
    ("they said the value is n + 5 \x96", "3 here. We can check it."),
    ("they said y = 5", "+ 3 = 8 here."),
    ("they said the value is (x + 1)", "- (x + 5) here."),
    ("they said the value is 2", "(n + 5) here."),
    ("they said the value is 1/2", "(4 + 5) here."),
    ("they said the value is 2n", "(n + 5) here."),
])
def test_math_broken_at_the_end_of_a_line(lines):
    assert ok(rows("The students looked at the table and then", *lines)) == []


@pytest.mark.parametrize("words", [
    "arcsin x = 1/2", "So arcsin x + 5 now.", "cosh x + sinh x = 5", "y = 2 sinh x + 1", "tanh x = 1/2", "lg x = 5", "sgn x = 1", "arg z = 5",
    "pi r^2 = 12", "pi d = 12", "So x + 5 theta now.",
])
def test_the_name_of_a_function_or_a_greek_letter_beside_the_math(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", [
    "Find P(A) + P(B) now.", "Let F(x) = x + 5 now.", "Use C(5, 2) + 1 now.", "Find F(2) - F(1) now.", "Use T(n - 1) + 2 now.",
    "Let f (x + 1) = 5 now.",
])
def test_a_letter_before_a_bracket_is_the_name_of_a_function(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", ["Is 12 > 5 x 2 true?", "Find 4 + 6 x 3 first.", "Solve y = 5 x 2 now.", "Work out 2n - 5 x 4 for me."])
def test_a_letter_x_between_numbers_is_a_times_sign(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", ["Find x if x < 45 000 here.", "He took n + 5 000 now.", "So x = 45 000 now."])
def test_thousands_set_apart_by_a_space(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", ["x = 2-1/2", "1-1/2 < 2", "2-1/2 + 3-1/4 = 5-3/4", "The set {x : x > 5} now", "A = {x : 0 < x < 5}", "For x, y > 5 now."])
def test_hyphen_fractions_and_set_colons(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words, x, y, long", [
    ("0.3 = 1/3", 72 + width("0."), 640 + 0.95 * 12, width("3")),
    ("0.3 = 1/3", 72 + width("0."), 640 + 1.05 * 12, width("3")),
    ("x = 5", 72, 640 + 1.0 * 12, width("x")),
])
def test_a_repeating_bar_that_sits_high(words, x, y, long):
    assert ok(t(words) + bar(x, y, long)) == []


@pytest.mark.parametrize("words", ["x+12", "x=12.5", "25+80=105", "1,250+10=1,260"])
def test_digits_that_stand_a_little_apart_are_not_cut(words):
    whole = {"x+12": "twelve", "x=12.5": "twelve point five", "25+80=105": "twenty five", "1,250+10=1,260": "one thousand"}[words]
    for gap in (0.12, 0.18, 0.2, 0.22):
        assert all(whole in s for s in ok(spread(words, gap)))


@pytest.mark.parametrize("words", ["1.6+5=6.6", "6.16x+5=9"])
def test_the_digits_before_the_point_are_not_cut_off(words):
    """From a real algebra book: "1.6 x 10^7" and "6.16e^12" with a little room after the point."""
    for gap in (0.1, 0.18, 0.2, 0.22):
        assert not [s for s in ok(spread(words, gap)) if s.startswith(("six plus", "sixteen"))]


def test_a_space_mark_between_digits_splits_them():
    narrow = f"BT /F1 12 Tf 60 Tz 72 640 Td (x = 2 1/4) Tj ET\n"          # letters pressed together: the space is 0.17 em wide
    assert ok(narrow) == []


@pytest.mark.parametrize("words", ["5 \u2022 7 = 35", "7 \u25b3 2 = 5"])
def test_a_drawing_between_two_numbers(words):
    assert sure(signs(words)) == []


def test_these_are_still_read():
    assert ok(t("The value is x + 12 now.")) == ["x plus twelve"]
    assert ok(rows("x + 2y = 8", "-2x + y = -6")) == ["x plus two y equals eight", "minus two x plus y equals minus six"]
    assert ok(rows("Solve 3x + 5 = 20 for x.", "Then check it.")) == ["three x plus five equals twenty"]
    assert ok(t("The point A(-4, 8) is here.")) == ["open parenthesis minus four comma eight close parenthesis"]
    worked = t("-7(5x - 6)", 72, 655) + t("Multiply each term by -7", 200, 655) + t("-35x + 42") + t("Our solution", 200)
    assert "minus thirty five x plus forty two" in ok(worked)
    assert ok(t("5 - 1/2 = x")) == ["five minus one half equals x"]
    assert ok(t("Total", 72, 656) + bar(72, 654.4, width("Total")) + t("x = 5")) == ["x equals five"]      # an underlined heading
