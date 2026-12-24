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
]


@pytest.mark.parametrize("line", NOT_MATH)
def test_school_text_is_never_sure_math(line):
    assert sure(line) == [], readings(line)


REAL = [("1/4 - 1/8", "one fourth minus one eighth"), ("12 - 7", "twelve minus seven"), ("x = 4", "x equals four"),
        ("V = Bh", "v equals b h"), ("9 - 5M", "nine minus five m"), ("3/4 = 75%", "three fourths equals seventy five percent"),
        ("Total: $5 + $3 + $2 = $10", "five dollars plus three dollars plus two dollars equals ten dollars"),
        ("1. 12 - 15", "twelve minus fifteen"), ("a. 6 - 8", "six minus eight"), ("Find 21 - 14", "twenty one minus fourteen"),
        ("$10 - 5", "ten dollars minus five"), ("3 - 8", "three minus eight")]


@pytest.mark.parametrize("line,speech", REAL)
def test_real_math_on_school_pages_stays_sure(line, speech):
    assert sure(line) == [speech] * len(LAYOUTS), readings(line)
