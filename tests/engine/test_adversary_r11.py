"""Job 060, reviewer round 11: every page here once gave a wrong reading with status ok; now the reader says "can't tell".
The browser-made pages of that round are rebuilt from the places their marks had. The last tests keep good readings alive."""
import pytest

from engine import reader

from .pdfmaker import make_pdf, type0_font
from .test_adversary import HF
from .test_adversary_ink import speeches
from .test_adversary_r6 import bar, line, ok, t, width

FROM = {ch: 65 + k for k, ch in enumerate("\u2211\u03a3\u0394\u221a\u2212\u2264\u2713")}


def marks(*parts) -> list[str]:
    """(text, x, y, size) in Helvetica; the marks in FROM come from a second font that names them. The readings that are sure."""
    out = ""
    for s, x, y, size in parts:
        for ch in s:
            if ch in FROM:
                out += f"BT /Z {size} Tf {x:.2f} {y} Td <{FROM[ch]:04x}> Tj ET\n"
                x += 0.7 * size
            else:
                out += t(ch, round(x, 2), y, size) if ch != " " else ""
                x += width(ch, size)
    fonts = dict(HF, **{"/Z": lambda w: type0_font(w, {c: ch for ch, c in FROM.items()}, 700)})
    return [s for status, s in speeches(make_pdf(out.encode("latin-1"), fonts)) if status == "ok"]


def in_a_row(*parts, x: float = 72, y: float = 640) -> list[str]:
    """Words, or (small text, how far up) beside each other."""
    placed = []
    for p in parts:
        s, up, size = (p, 0, 12) if isinstance(p, str) else (p[0], p[1], 7.44)
        placed.append((s, x, y + up, size))
        x += sum(0.7 * size if ch in FROM else width(ch, size) for ch in s)
    return marks(*placed)


@pytest.mark.parametrize("parts", [
    ("We know that 3.5", ("2", 4.8), " + 1 here."), ("Find 1.25", ("2", 4.8), " = x now."), ("1,250", ("2", 4.8), " = 5"), ("Find 0.8", ("x", 4.8), " < 0.1 now."),
])
def test_a_decimal_is_not_cut_before_its_power(parts):
    """The point stands a little off the digits, as in Arial and Verdana made by a browser."""
    placed, x = [], 72.0
    for p in parts:
        s, up, size = (p, 0, 12) if isinstance(p, str) else (p[0], p[1], 7.44)
        for ch in s:
            x += 0.6 if ch in ".," else 0
            placed.append((ch, x, 640 + up, size))
            x += width(ch, size) + (0.6 if ch in ".," else 0)
    good = {"We know that 3.5": "three point five", "Find 1.25": "one point two five", "1,250": "one thousand", "Find 0.8": "zero point eight"}[parts[0]]
    assert all(s.startswith(good) for s in marks(*placed))


@pytest.mark.parametrize("words", ["We know y = sin a here.", "So y = ln a here.", "x = 2 log a and so on.", "We know that F = m a here."])
def test_a_last_letter_a_is_not_dropped(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", ["5   3 = 8", "5    3 = 8", "5      3 = 8"])
def test_room_for_a_sign_between_two_numbers(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("shape", [
    "81 638 12 12 re S\n", ".8 g 81 638 12 12 re f 0 g\n", "82 639 m 92 639 l 87 648 l s\n", "1 w 83 640 m 91 648 l S\n1 w 83 648 m 91 640 l S\n",
    "93 644 m 93 647.3 90.3 650 87 650 c 83.7 650 81 647.3 81 644 c 81 640.7 83.7 638 87 638 c 90.3 638 93 640.7 93 644 c S\n",
])
def test_a_drawn_sign_between_two_numbers(shape):
    assert ok(t("5") + shape + t("3 = 8", 98)) == []


@pytest.mark.parametrize("base, box, rest", [("2", "80 646 6 6 re S\n", ("= 8", 89)), ("10", "86 646 6 6 re S\n", ("= 1000", 95))])
def test_a_small_box_for_the_power(base, box, rest):
    assert ok(t(base) + box + t(*rest)) == []


@pytest.mark.parametrize("words", [
    "m<A = 45", "m<1 + m<2 = 90", "If m<1 = 45 and m<2 = 45, stop.", "x + 4 = 7 (2)", "x + 4 = 7 [1]", "5 + 3 = 8 [2]", "[3] x + 4 = 7", "x + 3 = 8 /2",
    "x . y = 6", "AB . CD = 12", "5 . n = 20", "x . 3 = 8", "a.b = 5", "(x + 1) . (x + 2) = 5", "1 + 2 + 3 ...", "1 + 1/2 + 1/4 ... = 2",
    "R = r + 5", "T = t + 273", "A + a = 10", "5 +    = 8", "sin (a + b) = sin a cos b + cos a sin b", "sin 2x = 2 sin x cos x",
    "3 @ 5 = 15", "5 & 3 = 8", "1.5e-3 = 0.0015", "5e3 = 5000", "1,23,456 + 1", "12,34,567 + 1 = 12,34,568", "y = 1.250,5",
])
def test_typed_lines_with_two_meanings(words):
    assert ok(t(words)) == []


def test_typed_root_and_slash():
    for parts in (("x = \u221a3/3",), ("x = 5\u221a2/2",), ("\u221a3/2 + 1/2 = x",), ("\u221a16x", ("2", 4.8), " = 4x")):
        assert in_a_row(*parts) == []


def test_the_small_letters_of_a_sum_sign():
    under = [("\u2211", 80, 640, 18), ("i = 1", 78, 628, 7.4), ("n", 84, 656, 7.4), ("i", 94, 640, 12)]
    beside = [("\u2211", 80, 640, 18), ("i = 1", 93, 635, 7.4), ("n", 93, 652, 7.4), ("i", 112, 640, 12)]
    assert marks(*under) == [] and marks(*beside) == []


@pytest.mark.parametrize("left, right", [("3(4) + 1 ", " 13"), ("5 ", " 2 + 3"), ("2(3) + 4 ", " 11")])
def test_a_question_mark_over_the_equals_sign(left, right):
    x = 72 + width(left)
    assert marks((left + "=" + right, 72, 640, 12), ("?", x + 1.4, 648.5, 7.4)) == []


def test_capital_sigma_and_delta_before_a_letter():
    assert in_a_row("\u03a3x = 25") == [] and in_a_row("\u0394y = 5") == []


BRACE = "BT /F1 26 Tf 108 634 Td ({) Tj ET\n"


def test_a_piecewise_function_is_never_one_of_its_lines():
    page = t("f(x) =", 72) + BRACE + t("x + 1,", 118, 648) + t("x > 0", 165, 648) + t("2x,", 118, 632) + t("x < 0", 165, 632)
    assert ok(page) == []


@pytest.mark.parametrize("words", ["y = a sin x", "y = a sin bx", "v = u + at"])
def test_letters_that_make_a_word_together(words):
    assert ok(t(words)) == []


def test_a_raised_star_and_a_decimal_comma_to_a_power():
    assert in_a_row("x", ("*", 4.8), " = 5") == []
    assert in_a_row("3,5", ("2", 4.8), " = 12,25") == []


def test_these_are_still_read():
    assert ok(t("So m < 5.")) == ["m is less than five"]
    assert ok(t("The point (3, 5) is here.")) == ["open parenthesis three comma five close parenthesis"]
    assert ok(t("We found that x = 3.")) == ["x equals three"]
    assert ok(t("(This is the same as 86 - 54 = 32.)")) == ["eighty six minus fifty four equals thirty two"]
    assert ok(t("3. x + 4 = 7")) == ["x plus four equals seven"]
    assert ok(t("Total . . . . . . . . . x + 5 = 9"))[-1:] == ["x plus five equals nine"]
    assert "five halves" in ok(line("Is ", ("frac", "5", "2"), " a solution of this?"))
    assert "x minus one" in ok(t("Is x - 1 a factor of this?"))


def test_the_next_problem_beside_a_system_is_still_read():
    system = "BT /F1 26 Tf 72 634 Td ({) Tj ET\n" + t("x + y = 5", 84, 648) + t("x - y = 1", 84, 632)
    assert "y plus three equals four" in ok(system + t("y + 3 = 4", 300, 640))


def test_a_tick_over_the_equals_sign_is_a_check_mark():
    assert marks(("7 = 7", 72, 640, 12), ("\u2713", 81, 654, 8)) == ["seven equals seven"]
