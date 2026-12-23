"""Job 050 step 7, reviewer round 6: what stands beside the math. "20 divided by 4 = 5" is not "four equals five", and
in "a. x = 3    b. x = 4" the b belongs to the next problem. Every page here once gave a wrong reading with status ok.
"""
import pytest

from .pdfmaker import make_pdf
from .test_adversary import HELVETICA_WIDTHS, HF, text
from .test_adversary_ink import speeches


def width(s: str, size: float = 12) -> float:
    return sum(HELVETICA_WIDTHS[ord(c) - 32] if ord(c) < 127 else 556 for c in s) * size / 1000


def t(s: str, x: float = 72, y: float = 640, size: float = 12) -> str:
    return text(s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)"), x, y, size)


def bar(x: float, y: float, w: float) -> str:
    return f"{x} {y} {w} 0.6 re f\n"


def line(*parts, x: float = 72, y: float = 640) -> str:
    """Text, ("blank", width) for a drawn answer line, ("frac", top, bottom) and ("up", small raised text)."""
    out = ""
    for p in parts:
        if isinstance(p, str):
            out += t(p, x, y)
            x += width(p)
        elif p[0] == "blank":
            out += bar(x + 1, y - 1.5, p[1])
            x += p[1] + 2
        elif p[0] == "frac":
            w = max(width(p[1]), width(p[2])) + 2
            out += t(p[1], x + (w - width(p[1])) / 2, y + 6) + t(p[2], x + (w - width(p[2])) / 2, y - 7.5) + bar(x, y + 3.3, w)
            x += w + 0.5
        elif p[0] == "up":
            out += t(p[1], x + 0.3, y + 4.8, 7.44)
            x += width(p[1], 7.44) + 0.6
    return out


def said(content: str) -> list[tuple[str, str]]:
    return speeches(make_pdf(content.encode("latin-1"), HF))


def ok(content: str) -> list[str]:
    return [s for status, s in said(content) if status == "ok"]


@pytest.mark.parametrize("content", [
    t("5 feet 6 inches = 66 inches"), t("2 hours 30 minutes = 150 minutes"), t("4 tens 7 ones = 47"),
    t("3 hours 20 minutes + 40 minutes = 4 hours"), t("2 pounds 3 ounces = 35 ounces"),
    t("20 divided by 4 = 5"), t("5 less than 12 = 7"), t("5 multiplied by 3 = 15"), t("the product of 3 and 5 = 15"),
    t("negative 3 + 5 = 2"), t("sqrt 16 + 9 = 13"), t("Subtract 4 from 10 = 6"), t("5 more than x = 12"), t("Triple 5 = 15"),
    t("8 hours x $5 = $40"), t("3 bags x 5 apples per bag = 15 apples"), t("a x b = c"), t("x x x = 9"), t("3 for $5 = 15"),
], ids=lambda c: c[c.index("(") + 1:c.rindex(")")])
def test_words_before_the_math_are_part_of_it(content):
    assert ok(content) == []


@pytest.mark.parametrize("content", [
    line("47 = ", ("blank", 36), " tens + ", ("blank", 36), " ones"), t("47 = 4 tens 7 ones"),
    line(("frac", "3", "4"), " cup + ", ("frac", "1", "2"), " cup = 1 cup"),
    line("13 \xf7 4 = ", ("blank", 36), " R ", ("blank", 36)), t("20 / 6 = 3 remainder 2"),
], ids=["tens and ones blanks", "tens and ones", "cups", "remainder blanks", "remainder"])
def test_words_after_the_math_are_part_of_it(content):
    assert ok(content) == []


@pytest.mark.parametrize("content", [
    t("3 + 4 = 7    T    F"), t("5 + 3 =    [2]"), t("5 + 3 = 8  (A)"), t("y = 2x + 1   (1)"),
    t("x = 3   y = 4"), t("2x = 8   x = 4"), t("x + 1 = 3    -x = 5"), t("y = 2x + 1    x = 3    y = 7"),
], ids=lambda c: c[c.index("(") + 1:c.rindex(")")])
def test_parts_that_stand_far_apart_are_not_one_sum(content):
    assert ok(content) == []


@pytest.mark.parametrize("before, sign, after", [("x ", "<", " 5"), ("2x + 1 ", ">", " 9"), ("x = 5 ", "+", " 2")])
def test_a_line_under_a_sign_makes_another_sign(before, sign, after):
    assert ok(t(before + sign + after)) != []
    assert ok(t(before + sign + after) + bar(72 + width(before), 638.5, 7)) == []


def test_a_colon_after_a_value_is_no_ratio():
    assert ok(t("When x = 3: 2x + 1 = 7")) == [] and ok(t("If x > 0: 2x = 8")) == []
    assert ok(t("1:2 = 3:6")) == ["one to two equals three to six"]


@pytest.mark.parametrize("content", [
    line("Side", ("up", "2"), " = 25 cm + 3 cm"), t("5 +/- 3 = 2"), t("x to the 3rd = 27"), t("90\xba + 45\xba = 135\xba"),
    t("2x x 3 = 12"), t("6 x n = 42"),
], ids=["a word with a power", "plus or minus", "third", "typed degree sign", "x and times", "times a letter"])
def test_marks_that_can_mean_two_things(content):
    assert ok(content) == []


@pytest.mark.parametrize("content, spoken", [
    (t("1. 5 + 3    2. 6 - 2    3. 7 + 1"), ["five plus three", "six minus two", "seven plus one"]),
    (t("a. x = 3    b. x = 4    c. x = 5"), ["x equals three", "x equals four", "x equals five"]),
    (t("(a) x = 3  (b) x = 4"), ["x equals three", "x equals four"]),
    (t("(1) 3 + 4 = 7  (2) 5 + 1 = 6"), ["three plus four equals seven", "five plus one equals six"]),
], ids=["numbers", "letters", "brackets", "numbers in brackets"])
def test_labels_that_count_along_a_line_are_taken_out(content, spoken):
    assert ok(content) == spoken


def test_the_next_label_is_never_the_answer():
    got = [s for _, s in said(t("1. 5 + 3 =    2. 6 - 2 =    3. 7 + 1 ="))]
    assert "five plus three equals two" not in got and "six minus two equals three" not in got


@pytest.mark.parametrize("content, spoken", [
    (t("(4 + 2) x 3 = 18"), "open parenthesis four plus two close parenthesis multiplied by three equals eighteen"),
    (line("3", ("up", "2"), " x 4 = 36"), "three squared multiplied by four equals thirty six"),
    (t("25% x 80 = 20"), "twenty five percent multiplied by eighty equals twenty"),
    (t("-3 x -4 = 12"), "minus three multiplied by minus four equals twelve"),
    (t("2x(x + 1) = 4"), "two x open parenthesis x plus one close parenthesis equals four"),
    (line("3 + ", ("blank", 28), "= 9"), "three plus blank equals nine"),
], ids=["bracket", "power", "percent", "minus", "letter x stays", "a drawn blank that touches the sign"])
def test_the_letter_x_as_times_and_a_blank_at_a_sign(content, spoken):
    assert ok(content) == [spoken]


@pytest.mark.parametrize("content, spoken", [
    (t("If x = 3 and y = 4, find x + y = 7"), ["x equals three", "y equals four", "x plus y equals seven"]),
    (t("Let x = 5. Then 2x = 10"), ["x equals five", "two x equals ten"]),
    (t("x = 3 or x = -3"), ["x equals three", "x equals minus three"]),
    (t("Simplify: 3 + 4 x 2"), ["three plus four multiplied by two"]),
    (line("3 + 4 =  ", ("blank", 40)), ["three plus four equals blank"]),
], ids=["and, find", "then", "or", "simplify", "an answer line"])
def test_plain_sentences_are_still_read(content, spoken):
    assert ok(content) == spoken
