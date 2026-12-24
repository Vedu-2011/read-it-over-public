"""Working shown over several lines: "=" under "=". Joined only when the lines clearly belong together."""
import pytest

from engine.reader import read
from engine.tree import printed_lines

from .pdfmaker import make_pdf
from .test_finder import FONTS
from .test_worksheet_marks import bar, said, t


def ok(*parts: str) -> list[str]:
    return [s for status, s in said(*parts) if status == "ok"]


def test_equals_signs_under_each_other_are_one_reading():
    # Helvetica stand-in: every mark is 6 points wide, so "x " is 12 points and the "=" stands at 112
    assert ok(t(100, 700, 12, "x = 3 + 4 + 5"), t(112, 684, 12, "= 7 + 5"), t(112, 668, 12, "= 12.")) == \
        ["x equals three plus four plus five equals seven plus five equals twelve"]


def test_a_first_line_without_an_equals_sign():
    assert ok(t(112, 700, 12, "q + 84"), t(100, 684, 12, "= 84 + q.")) == ["q plus eighty four equals eighty four plus q"]


def test_a_chain_with_fractions():
    assert ok(t(88, 700, 12, "x = "), t(114, 707, 12, "6"), bar(112, 704, 10), t(114, 693, 12, "8"),
              t(100, 668, 12, "= "), t(114, 675, 12, "3"), bar(112, 672, 10), t(114, 661, 12, "4")) == \
        ["x equals six eighths equals three fourths"]


def test_the_tree_says_where_each_line_starts():
    got = read(make_pdf("\n".join([t(112, 700, 12, "q + 84"), t(100, 684, 12, "= 84 + q")]).encode(), FONTS))
    assert [r["tree"].get("lines") for r in got] == [[0, 3]]
    assert [len(p["c"]) for p in printed_lines(got[0]["tree"])] == [3, 4]


@pytest.mark.parametrize("parts, alone", [
    ([t(118, 716, 12, "12"), t(118, 700, 12, "15"), t(106, 684, 12, "= 27")], []),
    ([t(118, 716, 12, "12"), t(112, 700, 12, "+15"), t(100, 684, 12, "= 27")], []),
    ([t(112, 700, 12, "3 + 4"), t(112, 684, 12, "= 7")], []),
    ([t(100, 700, 12, "x = 3 + 4 +"), t(112, 684, 12, "= 7")], []),
    ([t(100, 700, 12, "x = 3 + 4"), t(112, 660, 12, "so we get this"), t(112, 640, 12, "= 9")], ["x equals three plus four"]),
    ([t(100, 700, 12, "x = 3 + 4"), t(112, 684, 12, "= 7 +")], []),
    ([t(100, 700, 12, "x = 3 + 4"), t(82, 684, 12, "2y"), t(112, 684, 12, "= 9")], ["x equals three plus four"]),
    ([t(100, 700, 12, "x = 3 + 4"), t(112, 640, 12, "= 9")], ["x equals three plus four"]),
], ids=["a column with no sign", "a column sum", "not lined up", "line above not finished", "words between",
        "last line not finished", "another left side", "too far down"])
def test_lines_that_do_not_belong_together_are_not_joined(parts, alone):
    assert ok(*parts) == alone


def test_an_answer_blank_can_end_a_chain():
    assert ok(t(100, 700, 12, "x = 3 + 4"), t(112, 684, 12, "= ____")) == ["x equals three plus four equals blank"]


def test_a_line_of_words_with_a_number_above_the_working_does_not_stop_the_engine():
    # fh4 060: this check called a helper by an old name, so the engine stopped on the math (wmcs-algebra p61, p62).
    # A number inside a printed line of words above is that line, not the top of a column sum.
    got = said(t(80, 716, 12, "page 5 of the book"), t(112, 700, 12, "q + 84"), t(100, 684, 12, "= 84 + q"))
    assert ("ok", "q plus eighty four equals eighty four plus q") in got
