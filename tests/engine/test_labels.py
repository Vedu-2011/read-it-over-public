"""Job 050 step 1: list numbers, dashes and bullets are not math, and a mixed number is not a power. Made-up pages."""
import pytest

from .test_check_whole import page, said_ok


def column(first: str, rows: list[str], gap: float = 24.0) -> list[tuple]:
    """A numbered list: labels in one column, the problems in the next."""
    out, y = [], 700
    for k, text in enumerate(rows):
        label = first.replace("N", str(k + 8)).replace("L", "abcdefgh"[k])
        out += [(72, y, 12, label), (72 + gap, y, 12, text)]
        y -= 30
    return out


ROWS = ["y = 3x - 7", "4x + 2 = 10", "y - 1 = 5x"]
SAID = ["y equals three x minus seven", "four x plus two equals ten", "y minus one equals five x"]


@pytest.mark.parametrize("label", ["N\\)", "N.", "N", "L\\)", "L.", "\\(N\\)"])
def test_list_labels_are_left_out(label):
    assert said_ok(page(*column(label, ROWS, 30.0))) == SAID


def test_a_tight_label_is_never_ok_as_math():
    """(10) right against its problem, under (8) and (9)."""
    assert [s for s in said_ok(page(*column("\\(N\\)", ROWS, 23.4))) if s not in SAID] == []


def test_a_label_before_a_plus_or_minus():
    got = said_ok(page(*column("L\\)", ["+ 2 - 3 + 5 = x", "- 4 + 9 = x", "+ 6 - 1 = x"])))
    assert got == ["plus two minus three plus five equals x", "minus four plus nine equals x",
                   "plus six minus one equals x"]


@pytest.mark.parametrize("text, spoken", [
    ("Problem 1 -   63 / 9 = 7", "sixty three ninths equals seven"),
    ("Problem 4 -  820 / 41 = 20", "eight hundred twenty over forty one equals twenty"),
    ("Example 3:  5x + 1 = 16", "five x plus one equals sixteen"),
])
def test_problem_number_and_its_dash(text, spoken):
    assert said_ok(page((72, 700, 12, text))) == [spoken]


@pytest.mark.parametrize("parts", [
    [(72, 700, 12, "6"), (88, 700, 12, "\\(x + 3\\) = 24")],                 # one number, no list: label or times?
    [(72, 700, 12, "-"), (84, 700, 12, "3x + 2 = 5")],                       # a bullet or a minus?
])
def test_one_that_could_be_either_is_cant_tell(parts):
    assert said_ok(page(*parts)) == []


def bar(x0, x1, y):
    return f"{x0} {y} m {x1} {y} l 0.5 w S"


def test_whole_numbers_of_mixed_numbers_in_a_column_stay():
    """5 3/4 over 6 3/4: the 5 and 6 count up like a list, but they belong to the fractions."""
    parts = []
    for k, y in ((5, 700), (6, 660)):
        parts += [(72, y, 12, str(k)), (80, y + 8, 12, "3"), (80, y - 8, 12, "4"), bar(79, 88, y + 4.5),
                  (96, y, 12, "liters")]
    assert said_ok(page(*parts)) == ["five and three fourths", "six and three fourths"]


def test_fraction_parts_in_a_column_are_no_labels():
    """1/4 < 2/8 and 3/6 = 5/8 set as stacked fractions at the start of the line."""
    parts = []
    for y, (a, b, sign, c, d) in ((700, "14<28"), (650, "36=58")):
        parts += [(72, y + 8, 12, a), (72, y - 8, 12, b), bar(71, 80, y + 4.5), (86, y, 12, sign),
                  (98, y + 8, 12, c), (98, y - 8, 12, d), bar(97, 106, y + 4.5)]
    assert said_ok(page(*parts)) == ["one fourth is less than two eighths", "three sixths equals five eighths"]


def small_fraction(x, y, n, d, size):
    return [(x, y + 5.4, size, n), (x, y - 3.6, size, d), bar(x - 0.5, x + 0.56 * size + 0.5, y + 3.7)]


def test_mixed_number_with_a_small_fraction_is_not_a_power():
    got = page((72, 700, 10, "45"), *small_fraction(83.6, 700, "1", "2", 8), (92, 700, 10, "+ 3 = x"))
    assert [r["speech"] for r in got] == ["forty five and one half plus three equals x"]


def test_tiny_low_fraction_after_a_number_is_never_ok():
    """Too small and too low to say: 45 1/2 or 45 to the one half."""
    parts = [(72, 700, 12, "45"), (85.6, 705.5, 7, "1"), (85.6, 699.8, 7, "2"), bar(85, 90, 704.6), (94, 700, 12, "= x")]
    assert said_ok(page(*parts)) == []


@pytest.mark.parametrize("text", ["4 cm x 60 = 240", "300 km x 1.2 / 0.5 = 720", "The cost is $90.50 kg - 30 = 60.50"])
def test_the_end_of_a_cut_expression_is_never_ok(text):
    wrong = {"sixty equals two hundred forty", "one point two over zero point five equals seven hundred twenty",
             "minus thirty equals sixty point five zero"}
    assert not wrong & set(said_ok(page((72, 700, 12, text))))


def test_a_decimal_that_goes_on_is_never_cut():
    """1/3 = 0.333... must not be read as one third equals zero."""
    parts = [(72, 708, 12, "1"), (72, 692, 12, "3"), bar(71, 80, 704.5), (86, 700, 12, "= 0.333\\205 The digit 3 repeats")]
    assert said_ok(page(*parts)) == []


def test_minus_with_a_number_before_it_keeps_the_number():
    assert "minus" not in [s.split()[0] for s in said_ok(page((72, 700, 12, "The rest is 80.50 - $30 = $50.50 now.")))]
