"""Job 060 step 2: short algebra typed inside a sentence ("equivalent to q + 84."), which the network passes over."""
import pytest

from engine.finder import PageTokens, algebra_runs
from engine.glyphs import read_pages
from engine.rules import PageMath

from .pdfmaker import make_pdf
from .test_adversary import HF
from .test_adversary_r6 import line, ok, said, t


@pytest.mark.parametrize("words,speech", [
    ("Find an equivalent expression to q + 84.", "q plus eighty four"),
    ("Find an equivalent expression to 3(5n).", "three open parenthesis five n close parenthesis"),
    ("Evaluate 10C \x96 8b for the values.", "ten c minus eight b"),
    ("One piece is (8 \x96 x) metres long.", "open parenthesis eight minus x close parenthesis"),
])
def test_short_algebra_in_a_sentence_is_read(words, speech):
    assert ok(t(words)) == [speech]


@pytest.mark.parametrize("words", [
    "Look at problem 3(b) in the book.", "See section 2(ab) of the law.", "The value of f(x) is given.",   # names, not products
    "Room x-15 is upstairs.", "Take a 70-year lamp.", "Years 7 \x96 8 only.",              # names and ranges
    "Choose x or 7 now.",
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
