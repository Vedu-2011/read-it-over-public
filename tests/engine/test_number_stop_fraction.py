"""Job fh4 080 step 2: a full stop between a number and a stacked fraction ("5.  3/7") makes the number a problem
number or the end of a sentence, never the whole number of a mixed number."""
from .test_adversary import never_wrong_ok, readings, text
from .test_finder import FONTS


def fraction(top: str, bottom: str, x: float = 112) -> str:
    return text(top, x, 607) + f"{x - 2} 604.5 10 0.6 re f\n" + text(bottom, x, 594)


def test_a_problem_number_with_a_stop_before_a_fraction_is_not_its_whole_number():
    got = readings(text("5.", 96) + fraction("3", "7"), FONTS)
    assert ("ok", "three sevenths") in got


def test_a_number_with_no_stop_before_a_fraction_is_still_doubted():
    never_wrong_ok(text("2", 100) + fraction("3", "4"), ["three fourths"], FONTS)


def test_a_stop_far_below_the_number_does_not_count():
    never_wrong_ok(text("2", 100) + text(".", 106, 590) + fraction("3", "4"), ["three fourths"], FONTS)
