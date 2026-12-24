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


@pytest.mark.parametrize("words", [
    "1 - 8 + 11 =    2 - 9 + 4 =", "1-24 + 3 =", "A - 8 + 11 =", "a-8 + 11 =", "No. 1 - 8 + 11 =", "15 - 7 - 6 =", "1 - 24 / 3 =",
    "1b 9 - 4 =", "2b 7 + 6 =", "2-A 3 + 4 =", "7-E 3 + 4 ="])
def test_a_start_that_can_name_the_problem_is_never_sure_with_no_answer(words):
    """Reviewer rounds 1 and 2: there is no answer on the page to compare with."""
    assert ok(t(words)) == []


def test_numbers_with_a_point_that_count_the_problems():
    assert ok(rows(["1.8 + 11 =", "2.9 - 4 =", "3.12 - 5 ="], 24)) == []
    assert ok(t("1.8 + 11 =") + t("2.9 - 4 =", 200)) == []
    assert ok(t("7.3 - 1.2 =")) == ["seven point three minus one point two equals"]


@pytest.mark.parametrize("words", ["$20 / 5 =", "$20/5 = $4", "$1200 / 12 ="])
def test_money_that_is_divided_is_never_sure(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words, heard", [
    ("9 - 4 =", "nine minus four equals"), ("9 + 4 - 2 =", "nine plus four minus two equals"), ("2b + 6 =", "two b plus six equals"),
    ("Find 9 - 4 =", "nine minus four equals"), ("9 - 4 + 2 = 7", "nine minus four plus two equals seven"), ("5 - 1/2 =", "five minus one half equals"), ("x - 3 = 4", "x minus three equals four")])
def test_a_real_subtraction_still_reads(words, heard):
    assert ok(t(words)) == [heard]


@pytest.mark.parametrize("lines", [
    ["A good tip is 15 to", "20% of the bill."], ["Use 1 or", "2% milk."], ["5 to", "10%"],
    ["What is 20% of", "60 students?"], ["Take 20% of", "x now"], ["20% of -5"], ["20% of x is 12"], ["Find 20% of y."],
    ["1. What is 20% of n?"], ["About 20% of 1.5 million people voted."], ["About 20% of 60 thousand"],
    ["Water makes up 60% to", "70% of the body."], ["Water makes up 60%", "to 70% of the body."], ["A tip of 15%", "- 20% is normal."],
    ["There are 20% of 60", "million people"], ["Find half of", "20% of 60."], ["3 times", "", "20% of 60"], ["$60 plus", "", "8% tax"],
    ["5 less than", "", "20% of 60"]])
def test_a_percent_that_goes_on_is_never_sure(lines):
    assert ok(rows(lines)) == [], said(rows(lines))


@pytest.mark.parametrize("lines", [
    ["20% of the class"], ["What is 20% of a number?"], ["Take 20% of", "the class. Then"], ["Save 20% of", "a lot of things"],
    ["Mix the flour and", "20% of the sugar."], ["A discount of", "20% is given."], ["Save 20% to help", "the class"]])
def test_a_percent_in_a_sentence_still_reads(lines):
    assert ok(rows(lines)) == ["twenty percent"], said(rows(lines))


def test_a_range_with_its_dash_in_a_column_of_its_own():
    assert ok(t("90%") + t("-", 136) + t("100%", 180)) == []
