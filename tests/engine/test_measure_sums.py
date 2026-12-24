"""Job 050 (fh4) step 3: a sum of two measures split at the unit. "[5/8] in -[1/8] in" was read as two sure pieces,
the second "minus one eighth", which is a negative number, not "take away an eighth of an inch". The same happened with
inch marks: 5/8" - 1/8". Both pieces now give "can't tell"; plain measures with no sign after them stay as they were.
"""
import pytest

from .pdfmaker import make_pdf
from .test_adversary import HF
from .test_adversary_ink import speeches
from .test_adversary_r6 import line


def read(*parts):
    return speeches(make_pdf(line(*parts).encode("latin-1"), HF))


def nothing_sure(got):
    assert got, "the page should still be found"
    assert all(status != "ok" for status, _ in got), got


FRAC_5_8, FRAC_1_8 = ("frac", "5", "8"), ("frac", "1", "8")


@pytest.mark.parametrize("parts", [
    ("[5/8] in -[1/8] in",),
    ("[", FRAC_5_8, "] in -[", FRAC_1_8, "] in"),
    ("[", FRAC_5_8, "] in - [", FRAC_1_8, "] in"),
    ("(5/8) in - (1/8) in",),
    (FRAC_5_8, '" - ', FRAC_1_8, '"'),
    (FRAC_5_8, '" + ', FRAC_1_8, '"'),
])
def test_two_measures_with_a_sign_are_not_two_sure_pieces(parts):
    nothing_sure(read(*parts))


def test_a_measure_alone_stays_sure():
    assert ("ok", "five centimeters minus two centimeters equals three centimeters") in read("5 cm - 2 cm = 3 cm")
    assert ("ok", "five dollars minus two dollars") in read("$5 - $2")


@pytest.mark.parametrize("unit", ["hr", "lb", "cup", "ft"])
def test_the_unit_after_the_last_fraction_is_not_dropped_from_a_sure_reading(unit):
    got = read(("frac", "3", "4"), f" {unit} + ", ("frac", "1", "2"), f" {unit}")
    assert got and all(status != "ok" or speech.endswith(unit) for status, speech in got), got
