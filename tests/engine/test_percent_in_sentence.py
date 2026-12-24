"""Job fh4 080 step 1: a plain percent in a sentence ("About 70% of the class"), which the network passes over."""
import pytest

from engine.finder import PageTokens, percent_runs
from engine.glyphs import read_pages
from engine.rules import PageMath

from .pdfmaker import make_pdf
from .test_adversary import HF
from .test_adversary_r6 import ok, said, t


@pytest.mark.parametrize("words,speech", [
    ("About 70% of the class came.", ["seventy percent"]),
    ("Prices rose 2.5% today.", ["two point five percent"]),
    ("The price went up by 15% last year.", ["fifteen percent"]),
    ("What number is 20% of 60? Find it.", ["twenty percent of sixty"]),
    ("He got 94%, 88%, and 85%.", ["ninety four percent", "eighty eight percent"]),
    ("You got 70% last week and 76% this week.", ["seventy percent", "seventy six percent"]),   # "and" after a word
    ("Lisa: 10% or 20%?", ["ten percent", "twenty percent"]),      # a colon, then a list of percents
    ("Prices (with PST and 5% GST).", ["five percent"]),
])
def test_a_plain_percent_in_a_sentence_is_read(words, speech):
    assert ok(t(words)) == speech


@pytest.mark.parametrize("words", [
    "Between 10-20% of people agree.",      # a range
    "From 10 to 20% more.",                 # a range in words
    "It grew 5,104% in ten years.",         # "5,104" can be a decimal comma
    "It grew 5, 104% fast.",                # a number split in two
    "Rates of 8%-10% apply.",               # a range
    "It is 100% - 15% today.",              # more math after it
    "So 15% = 115% of that.",               # more math after it
    "30% off $20 = $14",                    # one sum partly in words
    "Save 30% of $50 now.",                 # one sum partly in words
    "So $20 less 30% is the deal.",         # one sum partly in words
    "Tests 50% + HW 20%",                   # names of the parts of a grade
    "The original minus 20% of it.",        # a sum in words
    "It is 20% times the cost.",            # a sum in words
    "Between 10 and 20% of people.",        # "and" right after a bare number joins a range
    "It is 10 or 20% more.",                # "or" right after a bare number joins a range
    "So 10% or 20 more.",                   # "or" and a bare number go on after it
    "From 70% to 76% here.",                # "to" always joins a range
    "Time 10:30% no",                       # a colon touching the number
    "Add 10% and 5% equals 15%",            # one sum, not a list
])
def test_a_percent_that_may_be_part_of_more_is_never_sure_alone(words):
    assert not any(s.endswith("percent") for s in ok(t(words)))


def test_a_percent_at_the_end_of_a_line_waits_for_the_next_line():
    two = t("The tax on the bill is 25%", y=660) + t("of 80 dollars in all.", y=640)
    assert ok(two) == []
    other = t("The tax on the bill is 25%", y=660) + t("and that is all.", y=640)
    assert ok(other) == ["twenty five percent"]


def test_a_percent_at_the_start_of_a_line_is_not_sure_when_the_line_above_goes_on():
    two = t("So we know that x =", y=660) + t("25% of the total is here.", y=640)
    assert ok(two) == []
    assert said(two)


def test_the_rule_itself():
    def runs(words):
        page = read_pages(make_pdf(t(words).encode("latin-1"), HF))[0]
        return len(percent_runs(PageTokens(PageMath(page))))
    assert runs("About 70% of the class.") == 1
    assert runs("About 70 % of the class.") == 0      # the sign must touch the number
    assert runs("About 70%x of the class.") == 0      # something touches it after
    assert runs("No percent here at all.") == 0


def test_a_list_of_percents_that_ends_in_a_sum_is_not_a_list():
    assert "ten percent" not in ok(t("Add 10% and 5% = 15%"))
