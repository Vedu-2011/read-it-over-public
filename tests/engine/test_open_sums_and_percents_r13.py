"""Job fh7 050, reviewer round 1: problem numbers with a hyphen, and percents whose sentence goes on, were read as sure."""
import pytest

from .test_adversary_r6 import ok, said, t


def rows(lines, dy=15):
    return "".join(t(words, 72, 640 - k * dy) for k, words in enumerate(lines))


@pytest.mark.parametrize("words", [
    "1-  8 + 11 =", "1- 8 + 11 =", "a- 8 + 11 =", "1- 8 + 11 = 19", "1- 2x + 1 = 7", "Card 7 - 3 + 4 =", "Week 5 - 3 + 4 =",
    "Station 2 - 9 + 4 =", "Group B - 9 + 4 ="])
def test_a_problem_number_with_a_hyphen_is_never_sure(words):
    assert ok(t(words)) == []


def test_numbers_that_count_down_the_page_are_problem_numbers():
    assert ok(rows(["1 - 8 + 11 =", "2 - 9 + 4 =", "3 - 17 - 6 ="], 24)) == []
    assert ok(rows(["9 - 8 + 11 =", "7 - 2 + 4 =", "15 - 7 - 6 ="], 24)) == [
        "nine minus eight plus eleven equals", "seven minus two plus four equals", "fifteen minus seven minus six equals"]


@pytest.mark.parametrize("words, heard", [
    ("9 - 4 + 2 =", "nine minus four plus two equals"), ("Solve: 9 - 4 + 2 =", "nine minus four plus two equals"),
    ("Find 9 - 4 =", "nine minus four equals"), ("x - 3 = 4", "x minus three equals four")])
def test_a_real_subtraction_still_reads(words, heard):
    assert ok(t(words)) == [heard]


@pytest.mark.parametrize("lines", [
    ["A good tip is 15 to", "20% of the bill."], ["Use 1 or", "2% milk."], ["5 to", "10%"],
    ["What is 20% of", "60 students?"], ["Take 20% of", "x now"], ["20% of -5"], ["20% of x is 12"], ["Find 20% of y."],
    ["1. What is 20% of n?"], ["About 20% of 1.5 million people voted."], ["About 20% of 60 thousand"]])
def test_a_percent_that_goes_on_is_never_sure(lines):
    assert ok(rows(lines)) == [], said(rows(lines))


@pytest.mark.parametrize("lines", [
    ["20% of the class"], ["What is 20% of a number?"], ["Take 20% of", "the class. Then"], ["Save 20% of", "a lot of things"],
    ["Mix the flour and", "20% of the sugar."]])
def test_a_percent_in_a_sentence_still_reads(lines):
    assert ok(rows(lines)) == ["twenty percent"], said(rows(lines))
