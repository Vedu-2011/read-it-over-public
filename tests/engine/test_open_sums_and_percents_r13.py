"""Job fh7 050, reviewer round 1: problem numbers with a hyphen, and percents whose sentence goes on, were read as sure."""
import pytest

from .test_adversary_r6 import ok, said, t, width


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


# reviewer round 3

@pytest.mark.parametrize("post", ["", "APR"])
@pytest.mark.parametrize("big, small", [(12, 7.4), (12, 8), (14, 9), (18, 12)])
def test_cents_set_small_and_high_before_a_percent_sign(big, small, post):
    pre = "Rates from 3."
    x = 72 + width(pre, big) + 0.6
    page = t(pre, 72, 640, big) + t("49%", x, 640 + 0.718 * (big - small), small) + (t(post, x + width("49%", small) + 6, 640, big) if post else "")
    assert ok(page) == []


@pytest.mark.parametrize("word", ["to", "thru", "through", "-"])
def test_a_grading_scale_with_its_range_word_in_a_column_of_its_own(word):
    grades = [("A", "90", "100%"), ("B", "80", "89%"), ("C", "70", "79%")]
    assert ok("".join(t(g, 72, 640 - 18 * k) + t(a, 110, 640 - 18 * k) + t(word, 140, 640 - 18 * k) + t(b, 185, 640 - 18 * k)
                      for k, (g, a, b) in enumerate(grades))) == []


@pytest.mark.parametrize("lines", [
    ["1   - 8 + 11 =", "2   - 9 + 4 ="], ["A   - 8 + 11 =", "B   - 9 + 4 ="], ["101- 8 + 11 =", "102- 9 - 4 ="], ["101 - 8 + 11 =", "102 - 9 - 4 ="],
    ["1 : 8 + 11 =", "2 : 9 - 4 ="], ["12:4 + 2 ="], ["1.  - 8 + 11 =", "2.  - 9 + 4 ="], ["1* 8 + 11 ="], ["1+ 8 + 11 ="]])
def test_more_ways_to_number_a_sum_with_no_answer(lines):
    assert ok(rows(lines, 24)) == [], said(rows(lines, 24))


def test_a_dash_a_tab_after_the_number_of_the_problem():
    assert ok(t("1") + t("- 8 + 11 =", 108)) == []


@pytest.mark.parametrize("blank", ["95 638 m 160 638 l S\n", "0.8 g 95 636 40 14 re f 0 g\n"])
def test_a_percent_of_a_drawn_blank_is_only_part_of_its_sentence(blank):
    x = 72 + width("20% of", 12) + 5
    assert ok(t("20% of") + blank.replace("95 ", f"{x:.0f} ", 1) + t("is 12", 180)) == []


@pytest.mark.parametrize("words, heard", [
    ("1.5 + 2.4 =", "one point five plus two point four equals"), ("3.25 - 2.75 =", "three point two five minus two point seven five equals"),
    ("1) 9 - 4 + 2 =", "nine minus four plus two equals"), ("1. 12 - 5 + 3 =", "twelve minus five plus three equals"),
    ("-8 + 11 =", "minus eight plus eleven equals"), ("100 - 8 =", "one hundred minus eight equals")])
def test_plain_drills_still_read_after_round_3(words, heard):
    assert ok(t(words)) == [heard], said(t(words))
