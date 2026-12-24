"""Job fh7 050 step 3a (strict read, item 6): two readings that were wrong and marked ok. A dot DRAWN over a digit makes
it repeat (7.5716 with a dot on the 6), and "3 m/s" is a speed, not "three m divided by s"."""
import pytest

from .test_adversary_r6 import ok, said, t, width


def dot(x: float, y: float, r: float = 0.85) -> str:
    """A round dot, drawn the way a drawing program does it."""
    k = 0.5523 * r
    return (f"{x - r} {y} m {x - r} {y + k} {x - k} {y + r} {x} {y + r} c {x + k} {y + r} {x + r} {y + k} {x + r} {y} c "
            f"{x + r} {y - k} {x + k} {y - r} {x} {y - r} c {x - k} {y - r} {x - r} {y - k} {x - r} {y} c f\n")


SUM = "4.543 / 0.6 = 7.5716"
LAST = 72 + width(SUM) - width("6") / 2


def test_a_dot_drawn_over_the_last_digit_is_never_read_past():
    assert len(ok(t(SUM))) == 1
    for up in (9.4, 10.2, 11.5):
        got = said(t(SUM) + dot(LAST, 640 + up))
        assert got and not [g for g in got if g[0] == "ok"], up


def test_a_square_dot_and_two_dots_over_two_digits_count_too():
    first = 72 + width(SUM) - width("716") + width("7") / 2
    assert ok(t(SUM) + f"{LAST - 0.8} 649.4 1.6 1.6 re f\n") == []
    assert ok(t(SUM) + dot(first, 650) + dot(LAST, 650)) == []


def test_marks_that_are_no_repeating_dot_change_nothing():
    want = ok(t(SUM))
    assert ok(t(SUM) + dot(LAST, 664)) == want                                                    # far above it
    assert ok(t(SUM) + "".join(f"{72 + 1.4 * k} 650 0.5 1 re f\n" for k in range(90))) == want    # a dotted border


@pytest.mark.parametrize("words", [
    "3 m/s = x/3", "2 m/s = x/2", "v = 3 m/s", "v = 3m/s", "v = 3 m / s", "a = 9.8 m/s2", "v = 60 km/h", "c = 5 g/L", "d = 7 g/cm",
    "r = 40 L/min", "x = 111 m/s",
])
def test_a_unit_rate_is_never_a_division(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words,speech", [
    ("x = 3 m/n", "x equals three m divided by n"), ("y = 3m/n", "y equals three m divided by n"),
    ("h = 2 A/b", "h equals two a divided by b"), ("v = d/t", "v equals d over t"),
])
def test_letters_that_are_no_units_still_read(words, speech):
    assert ok(t(words)) == [speech]


def test_a_stacked_unit_rate_is_no_fraction_of_letters():
    from .test_adversary_r6 import line
    assert ok(line("v = 3 ", ("frac", "m", "s"))) == []
    assert ok(line("v = ", ("frac", "d", "t"))) == ["v equals d over t"]
