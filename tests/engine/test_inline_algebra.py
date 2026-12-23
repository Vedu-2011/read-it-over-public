"""Job 060 step 2: short algebra typed inside a sentence ("equivalent to q + 84."), which the network passes over."""
import pytest

from engine.finder import PageTokens, algebra_runs
from engine.glyphs import read_pages
from engine.rules import PageMath

from .pdfmaker import make_pdf
from .test_adversary import HF
from .test_adversary_r6 import line, ok, said, t, width


@pytest.mark.parametrize("words,speech", [
    ("Find an equivalent expression to q + 84.", "q plus eighty four"),
    ("Find an equivalent expression to 3(5n).", "three open parenthesis five n close parenthesis"),
    ("Evaluate 10C \x96 8b for the values.", "ten c minus eight b"),
    ("One piece is (8 \x96 x) metres long.", "open parenthesis eight minus x close parenthesis"),
    ("The first rate is greater because 1.25 < 0.3.", "one point two five is less than zero point three"),
])
def test_short_algebra_in_a_sentence_is_read(words, speech):
    assert ok(t(words)) == [speech]


@pytest.mark.parametrize("words", [
    "Look at problem 3(b) in the book.", "See section 2(ab) of the law.", "The value of f(x) is given.",   # names, not products
    "Room x-15 is upstairs.", "Take a 70-year lamp.", "Years 7 \x96 8 only.",              # names and ranges
    "Choose x or 7 now.", "Click File > 3 > 4 now.",
])
def test_names_and_ranges_are_not_algebra(words):
    assert said(t(words)) == []


@pytest.mark.parametrize("words", ["Find twice q + 84.", "Find half of q + 84.", "The value q + 84 squared.", "The value 4x + 7 over 3."])
def test_words_that_change_it_still_count(words):
    assert ok(t(words)) == []


def test_nothing_is_cut_off_at_the_edges():
    assert ok(line("Work out q + 84", ("up", "2"), " now.")) != ["q plus eighty four"]


def test_the_rule_itself_wants_words_on_both_sides():
    def runs(words):
        page = read_pages(make_pdf(t(words).encode("latin-1"), HF))[0]
        return len(algebra_runs(PageTokens(PageMath(page))))
    assert runs("Work out q + 84.") == 1
    assert runs("Work out q + 84") == 0                 # it may go on in the next line
    assert runs("q + 84 is big.") == 0                  # it may have begun in the line above
    assert runs("The value is 5 + 3 n for all.") == 0   # a space with no sign
    assert runs("This is so because 1.25 > 0.3.") == 1
    assert runs("This is so because 0.1 < 1.25 < 3 here.") == 0        # only one sign, never half of a chain
    assert runs("This is so because 1.25 >0.3.") == 0                  # uneven spaces
    assert runs("This is so because 1.25 > 0.3 + 2.") == 0


def test_a_bar_over_the_last_digit_is_never_dropped():
    """3.3 with a bar over the 3 repeats forever; "three point three" would be another number."""
    words = "The rate is greater because 1.25 < 3.3."
    x1 = 72 + width("The rate is greater because 1.25 < 3.3")
    assert ok(t(words)) == ["one point two five is less than three point three"]
    dots = "".join(t("\x96", x1 - 6.5 + k, 648, 2) for k in range(6))           # New York draws it as six tiny dashes
    for bar in (f"q 0.5 w {x1 - 6.4:.2f} 650.5 m {x1:.2f} 650.5 l S Q\n", f"{x1 - 6.4:.2f} 650.2 6.4 0.5 re f\n", dots):
        assert not any("three point three" in s for s in ok(t(words) + bar))
