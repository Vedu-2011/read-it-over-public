"""Job fh7 050 step 3c (strict read, item 12): marks inside a web address are never boxed as math."""
import pytest

from engine.glyphs import read_pages
from engine.links import address_marks
from engine.rules import PageMath

from .pdfmaker import make_pdf
from .test_adversary import HF
from .test_adversary_r6 import ok, said, t


@pytest.mark.parametrize("words", [
    "data.census.gov/cedsci/table?q=DP05&g=0100000US.04000.001&tid=ACSDP1Y2014.DP05",
    "See https://www.example.org/a/b?x=3&y=4+5 for more.",
    "Go to www.example.com/3/4=12 now.",
    "Write to math-7+8=15@example.org today.",
    "(example.edu/1/2/3-4=5)",
])
def test_an_address_holds_no_math(words):
    assert said(t(words)) == []


def test_the_second_line_of_an_address_is_part_of_it():
    first, second = "data.census.gov/cedsci/table?q=B19013&vintage", "=2018&g=0100000US.04000.001"
    assert said(t(first, y=640) + t(second, y=626)) == []
    assert said(t("x + 4 = 7", y=640) + t(second, y=626))        # not under an address: left as it was


def test_math_beside_and_under_an_address_still_reads():
    want = ok(t("3 + 4 = 7"))
    assert want == ["three plus four equals seven"]
    assert ok(t("www.example.org/a=5", y=660) + t("3 + 4 = 7", y=640)) == want
    assert ok(t("3 + 4 = 7", y=660) + t("www.example.org/a=5", y=640)) == want
    assert ok(t("3 + 4 = 7", x=72) + t("example.org/a=5", x=300)) == want


@pytest.mark.parametrize("words", ["x = 3.5", "a.b = 4", "y = 2x + 1", "No. 5 = five", "3/4 + 1/4 = 1", "end.Us = 4", "f_1 = 3", "A & B = 7"])
def test_math_is_never_an_address(words):
    page = read_pages(make_pdf(t(words).encode("latin-1"), HF))[0]
    assert address_marks(PageMath(page)) == set()
