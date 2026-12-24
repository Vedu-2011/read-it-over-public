"""Job fh4 070, step 4: a fresh reviewer made up a school flyer, a letterhead, a bell schedule and a score sheet. Each
line in NOT_MATH came back "ok" with a wrong reading such as "five dollars minus ten dollars" or "one divided by two
day". They must now be "can't tell" or not found. The real math in REAL must stay sure, read the same way.

Drawn the same three ways as test_phones_and_ranges (one run per line, one run per word, Google Docs' Arial), at two
sizes, alone and as the last line under other text."""
import pytest

from .test_phones_and_ranges import LAYOUTS, readings, sure

NOT_MATH = [
    # flyer
    "Thursday, 12/17/2026, 6 - 8 PM", "Tickets $5 - $10 at the door", "5 - $10", "Winter Break 12/21 - 1/1", "Open to grades K - 5",
    "Questions? Call 555-1234 x12", "Ages (3 - 5)", "(6 - 8)", "1/2 day Friday", "3/4 cup flour", "1/4 mile run",
    "3 kids + 1 adult", "2 adults + 2 kids", "Family (2 + 2) $20",
    # letterhead
    "Fairview, CA 95123-4567", "95123 - 4567", "Main office +1 (707) 555-0123", "Ref. No. 2026-0147", "Re: 2026-27 Calendar",
    "Per Ed Code 48900(a)-(e)", "School hours are 8 - 3", "See p. 12 - 15",
    # schedule
    "Bell Schedule 2026-27", "Week 1/4 - 1/8", "12/21 - 12/25", "3/23 - 3/27", "11/26 - 11/27", "M-F 9 - 5", "9 - 5 M-F",
    "9 - 5 daily", "60 - 70 F",
    # score sheet and grading scale
    "A = 90 - 100%", "90-100 A", "Tests 50% + HW 20%", "21 - 14 Lions", "25 - 20, 23 - 25, 15 - 12", "8/10 FT",
    "Season 2025-26", "1 = Yes", "2 = No", "2 = In", "2 = At",
    # second reviewer: a range set equal to a price, a count or a name; grading lines and scores that go down; a word
    # or capitals in brackets after a score; a header before it; a date with the year first
    "Ages 6-8 = $5", "Grades 3-5 = 12", "Gr 6-8 = Gym", "6-8 = 45 min", "100 - 90 A", "89 - 80 B", "89 - 80 = B",
    "A+ 97 - 100", "A+ (97 - 100)", "9 - 5 (Mon)", "21 - 14 (home)", "12 - 7 (Lions)", "3 - 2 (OT)", "4 - 2 (2OT)",
    "9 - 5 (M-F)", "21 - 14 W", "12 - 10 L", "21 - 14: Lions", "9 - 5, daily", "21 - 14 - W", "W-L 8-4", "W/L 8 - 4",
    "2026 - 12 - 23",
    # third reviewer: prices with cents, a range in square brackets or braces, a grading line with a colon
    "Ages 6-8 = $5.00", "Grades 3-5 = $2.50", "Ages 6 - 8 = 5.50", "Gr 6-8 = 1.5", "K-5 = $2.50", "[6 - 8]", "[90 - 100]",
    "{6 - 8}", "90 - 100: A", "93 - 100: A",
]


@pytest.mark.parametrize("line", NOT_MATH)
def test_school_text_is_never_sure_math(line):
    assert sure(line) == [], readings(line)


REAL = [("1/4 - 1/8", "one fourth minus one eighth"), ("12 - 7", "twelve minus seven"), ("x = 4", "x equals four"),
        ("V = Bh", "v equals b h"), ("9 - 5m", "nine minus five m"), ("3/4 = 75%", "three fourths equals seventy five percent"),
        ("Total: $5 + $3 + $2 = $10", "five dollars plus three dollars plus two dollars equals ten dollars"),
        ("1. 12 - 15", "twelve minus fifteen"), ("a. 6 - 8", "six minus eight"), ("Find 21 - 14", "twenty one minus fourteen"),
        ("$10 - 5", "ten dollars minus five"), ("3 - 8", "three minus eight")]

# The second reviewer found real worksheet lines the rules above had made "can't tell": a label that sets the problem
# ("Practice", "Bonus:", "Problem 3:", "Part A") and fractions that are not in lowest terms (1/4 - 2/8).
WORKSHEET = [("Practice 12 - 7", "twelve minus seven"), ("Bonus: 12 - 7", "twelve minus seven"),
             ("Problem 3: 15 - 8", "fifteen minus eight"), ("Estimate 48 - 21", "forty eight minus twenty one"),
             ("Draw 12 - 7", "twelve minus seven"), ("Then 8 - 3", "eight minus three"), ("Part A 12 - 7", "twelve minus seven"),
             ("Practice: 3/4 - 1/2", "three fourths minus one half"), ("1/4 - 2/8", "one fourth minus two eighths"),
             ("3/4 - 6/8", "three fourths minus six eighths"), ("1/2 - 3/6", "one half minus three sixths"),
             ("1/3 - 1/15", "one third minus one fifteenth"), ("3/10 - 4/15", "three tenths minus four fifteenths"),
             ("1/6 - 1/18", "one sixth minus one eighteenth"), ("7/9 - 7/18", "seven ninths minus seven eighteenths"),
             ("12 - 7 = 5", "twelve minus seven equals five"), ("6 - 8 = -2", "six minus eight equals minus two"),
             ("A = 12 - 7", "a equals twelve minus seven"), ("5x = 2 - 17", "five x equals two minus seventeen"),
             ("x + 97 - 100", "x plus ninety seven minus one hundred"), ("12 - 7 = x", "twelve minus seven equals x")]


@pytest.mark.parametrize("line,speech", REAL + WORKSHEET)
def test_real_math_on_school_pages_stays_sure(line, speech):
    assert sure(line) == [speech] * len(LAYOUTS), readings(line)

# A third fresh reviewer: item labels and directions before a difference, a word after it, percent work (1 - 15%),
# subtracting across zeros (2000 - 1), code-breaker letters (12 - 7 = N), fractions over one number and place value.
REVIEW3 = [
           ('Step 1: 12 - 7', 'twelve minus seven'),
           ('Ex. 1: 12 - 7', 'twelve minus seven'),
           ('Find the value of 20 - 4 - 3', 'twenty minus four minus three'),
           ('Hint: 12 - 7', 'twelve minus seven'),
           ('Your turn: 12 - 7', 'twelve minus seven'),
           ('Try this: 12 - 7', 'twelve minus seven'),
           ('Directions: 12 - 7', 'twelve minus seven'),
           ('Equation: 12 - 7', 'twelve minus seven'),
           ('Number sentence: 15 - 8', 'fifteen minus eight'),
           ('Circle 12 - 7', 'twelve minus seven'),
           ('Complete 12 - 7', 'twelve minus seven'),
           ('Explain 12 - 7', 'twelve minus seven'),
           ('Regroup 52 - 18', 'fifty two minus eighteen'),
           ('Make ten 13 - 5', 'thirteen minus five'),
           ('Order of operations: 20 - 4 - 3', 'twenty minus four minus three'),
           ('12 - 7 equals', 'twelve minus seven'),
           ('Explain why 15 - 8 is 7', 'fifteen minus eight'),
           ('1 - 15%', 'one minus fifteen percent'),
           ('x = 1 - 30%', 'x equals one minus thirty percent'),
           ('1 - 5% = 95%', 'one minus five percent equals ninety five percent'),
           ('2000 - 1 = 1999', 'two thousand minus one equals one thousand nine hundred ninety nine'),
           ('2001 - 2', 'two thousand one minus two'),
           ('2000 - 12 - 5', 'two thousand minus twelve minus five'),
           ('12 - 7 = N', 'twelve minus seven equals n'),
           ('15 - 8 = A', 'fifteen minus eight equals a'),
           ('11/13 - 2/13', 'eleven thirteenths minus two thirteenths'),
           ('12/13 - 1/13', 'twelve thirteenths minus one thirteenth'),
           ('2 tens + 3', 'two tens plus three'),
           ('3 hundreds + 4 tens + 5', 'three hundreds plus four tens plus five'),
           ('5 dimes + 3', 'five dimes plus three'),
]


@pytest.mark.parametrize("line,speech", REVIEW3)
def test_worksheet_lines_found_by_the_third_reviewer_stay_sure(line, speech):
    assert sure(line) == [speech] * len(LAYOUTS), readings(line)


def test_a_list_after_solve_stays_sure():
    line = "Solve: 15 - 8, 12 - 7, 9 - 4"
    want = ["fifteen minus eight", "twelve minus seven", "nine minus four"]
    assert sorted(sure(line)) == sorted(want * len(LAYOUTS)), readings(line)


# A fourth fresh reviewer (on 2d5a005): dates on the same day of the month, a grading line down to 0, a percent range
# with a plus or in brackets, raffle values, tennis doubles, a list of times after a label, a score at the start of
# a sentence and a quarter score. Each was sure and wrong on 2d5a005.
REVIEW4_NOT_MATH = ["9/1 - 10/1", "12/1 - 1/1", "3/23 - 4/23", "11/13 - 12/13", "10/15 - 11/15", "59 - 0 = F", "59 - 0 = E",
                    "B+ 87 - 89%", "A+ 97 - 100%", "(90 - 100%)", "(60 - 70\u00b0F)", "Value 10 - 20", "Value: 10 - 20",
                    "Estimated value 10 - 20", "Retail value 25 - 50", "Doubles 6 - 3", "Doubles: 6 - 3, 6 - 4",
                    "No. 1 Doubles 6 - 3, 6 - 4", "Practice: 3 - 5, 6 - 8", "Soccer practice: 3 - 5, 6 - 8",
                    "Practice 3 - 5, 6 - 8", "Then 9 - 10, 10 - 11", "21 - 14 is the final score", "9 - 5 means office hours",
                    "21 - 14 gives us first place", "Q1: 7 - 3", "2 quarters + 1 adult"]


@pytest.mark.parametrize("line", REVIEW4_NOT_MATH)
def test_school_lines_found_by_the_fourth_reviewer_are_never_sure(line):
    assert sure(line) == [], readings(line)


# Worksheet lines I let go to "can't tell" because a school line looks the same to the rules: "Q4. 12 - 7" reads
# like the quarter score "Q1: 7 - 3", and "Doubles 12 - 6" like the tennis score "Doubles 6 - 3".
@pytest.mark.parametrize("line", ["Q4. 12 - 7", "Doubles 12 - 6"])
def test_worksheet_lines_that_look_like_scores_are_cant_tell(line):
    assert sure(line) == [], readings(line)


@pytest.mark.parametrize("line,speech", [("15 - 8 is 7", "fifteen minus eight"),
                                         ("15 - 8 is what", "fifteen minus eight"), ("Solve: 15 - 8, 12 - 7", None)])
def test_sums_after_the_fourth_reviewers_fixes_stay_sure(line, speech):
    got = sure(line)
    assert got and (speech is None or got == [speech] * len(LAYOUTS)), readings(line)


# A fifth fresh reviewer (on 9f01829): a word or bracket after a pair that only a label sets (Practice, Review, Then),
# grading rows with the letter first, "is how / is what" in a sentence, and a date on the 21st or later.
REVIEW5_NOT_MATH = ["Practice: 11 - 1 (Sat)", "Practice 12 - 2 daily", "Then 12 - 2 lunch", "Practice: 12 - 2, 3 - 5",
                    "Practice: 12 - 2 is cancelled", "A 100 - 90", "B 89 - 80", "C 79 - 70", "D 69 - 60", "F 59 - 0", "E 59 - 0",
                    "A: 100 - 90", "21 - 14 is how we won", "21 - 14 is what we needed", "9 - 5 is what I work",
                    "12/21 - 1/21", "12/23 - 1/23"]


@pytest.mark.parametrize("line", REVIEW5_NOT_MATH)
def test_school_lines_found_by_the_fifth_reviewer_are_never_sure(line):
    assert sure(line) == [], readings(line)


@pytest.mark.parametrize("line,speech", [("Explain why 15 - 8 is 7", "fifteen minus eight"),
                                         ("Solve: 12 - 2 (show work)", "twelve minus two"),
                                         ("Part A 12 - 7", "twelve minus seven")])
def test_sums_asked_for_stay_sure_after_the_fifth_reviewers_fixes(line, speech):
    assert sure(line) == [speech] * len(LAYOUTS), readings(line)
