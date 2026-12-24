"""Look-alikes from school letters, flyers, schedules and score sheets that are read as math (fh4 job 070, step 4).

A fresh reviewer made up a flyer, a letterhead, a schedule and a score sheet and found lines read as sure math:
grading scales (A = 90 - 100%), price and date ranges ($5 - $10, 12/21 - 1/1), school years (2026-27), phone
numbers with an extension (555-1234 x12) or a country code (+49 (30) 1234-5678), grade bands (K - 5), code
sections (48900(a)-(e)), weights (Tests 50% + HW 20%), a price after a sum ((2 + 2) $20) and answer keys
(1 = Yes, 2 = No). Every rule here only lowers a reading to "can't tell"; none makes one sure.

school_row(row) looks at the math alone. range_in_words(items, before, after) also looks at the words beside it.
A typed dash means a hyphen or an en dash, not the true minus sign (U+2212): a range is always typed, and on the
practice files real subtraction with the true minus is common, so it is left alone.
"""
from __future__ import annotations

from math import gcd

TYPED = set("-\u2010\u2011\u2013")
OPEN, CLOSE = set("([{"), set(")]}")
YEARS = range(1900, 2100)
GRADES = 12                  # "K - 5" ... "K - 12"
AREA_CODE = range(1, 5)      # digits inside the brackets of "+49 (30) 1234-5678", "(495) 123-45-67"
# Words that set a sum to work on: with one of these right before it, "9 - 5" is a problem, not a range or a score.
LEADS = {"subtract", "subtracting", "solve", "find", "compute", "calculate", "evaluate", "simplify", "estimate", "write",
         "rewrite", "show", "check", "model", "use", "try", "add", "work", "answer", "expression", "difference", "problem",
         "what", "whats", "equals", "practice", "bonus", "challenge", "draw", "then", "review", "part", "example", "exercise",
         "question", "step", "ex", "mental", "warm", "hint", "turn", "this", "directions", "equation", "sentence",
         "circle", "complete", "determine", "fill", "explain", "why", "regroup", "ten", "operations"}
# Words that set every sum of a list after them: "Solve: 15 - 8, 12 - 7". Not labels like Practice or Bonus, which
# also head a list of times or scores ("Practice: 3 - 5, 6 - 8").
SETS_A_LIST = {"subtract", "solve", "find", "compute", "calculate", "evaluate", "simplify", "estimate", "complete"}
# Words that ask for work on the sum itself. Only these keep "12 - 2 (Sat)" or "12 - 2 lunch" a sum; a label such as
# Practice, Review, Bonus or Then also heads times and scores ("Practice: 11 - 1 (Sat)").
ASKS_FOR_WORK = SETS_A_LIST | {"subtracting", "what", "whats", "add", "answer", "write", "rewrite", "explain", "why", "draw",
                               "circle", "fill", "determine", "regroup", "check", "use", "try", "work", "model"}
OF_A_SUM = {"value", "difference", "sum", "result", "answer"}
# Words after the math that keep it a sum when a number, a sign or the end of the line follows: "12 - 7 equals",
# "15 - 8 is 7", but not "21 - 14 is the final score".
AFTER_SUM = {"equals", "is", "makes", "means", "gives", "plus", "minus", "times"}
# Words after a number that name its place or coin: "2 tens + 3" is place value, not a count of things.
PLACE_WORDS = {"ones", "tens", "hundreds", "thousands", "tenths", "hundredths", "dimes", "nickels", "pennies",
               "cents", "dollars"}
GRADE_LETTERS = set("ABCDEF")
GRADE_SCALE = range(50, 101)  # "89 - 80 = B": both numbers on a grading scale ("59 - 0 = F" too)
ASKING = {"what", "how"}     # "What is 9 - 5?"
IS = {"is", "are", "was", "were"}
ANSWERS = {"yes", "no", "ok", "go", "up", "on", "off", "maybe", "true", "false", "none", "other", "never", "always", "in", "at",
           "out", "na"}
PAGE = {"p", "P"}           # "p. 12 - 15" is a page range, not the item letter of a choice
MONTHS, DAYS = range(1, 13), range(1, 32)
# Days past 12 that a worksheet almost never puts under a fraction bar in lowest terms (1/15, 3/16, 1/18 and 4/25 do occur).
ODD_DAYS = {13, 17, 19, 21, 22, 23, 26, 27, 29, 31}
LATE_DAY = 21                # "12/21 - 1/21" is a date even with the same number under both bars
ZIP, ZIP4 = 5, 4             # "95123-4567"


def _op(node: dict, signs) -> bool:
    return node["t"] == "op" and node["v"] in signs


def _num(node: dict, digits=None) -> bool:
    return node["t"] == "num" and node["v"].isdigit() and (digits is None or len(node["v"]) in digits)


def _value(node: dict) -> float | None:
    try:
        return float(node["v"].replace(",", "")) if node["t"] == "num" else None
    except ValueError:
        return None


def school_row(row: dict, whole: bool = True) -> list[str]:
    """whole: this row is the whole math, not the top of a fraction or a bracket inside it."""
    kids = row["c"]
    out = []
    for k, node in enumerate(kids):
        if _op(node, TYPED):
            out += _dash(kids, k)
    out += _bracket_area_code(kids) + _label_before_percent(kids) + _price_after(kids) + _answer_word(kids)
    if whole:
        out += _only_a_range(kids) + _range_equals(kids) + _year_month_day(kids)
    out += _dates(kids) + _slash_then_word(kids) + _some_numbers_named(kids)
    return out[:1]


def _dash(kids: list, k: int) -> list[str]:
    left, right = kids[:k], kids[k + 1:]
    if not left or not right:
        return []
    a, b = left[-1], right[0]
    if b["t"] == "op" and b["v"] == "$" and len(right) > 1:
        b = right[1]
    if len(left) > 1 and _op(left[-1], {"%"}):
        a = left[-2]
    va, vb = _value(a), _value(b)
    up = va is not None and vb is not None and va <= vb
    if up and (len(left) > 1 and _op(left[-2], {"$"}) or _op(right[0], {"$"}) and _num(a)):
        return ["two amounts of money with a dash, like $5 - $10 or 5 - $10: a price range, not a subtraction"]
    after = right[1:] if right[0] is b else right[2:]
    alone = all(n is a or n is b or _op(n, TYPED | OPEN | CLOSE | {"%", "\u00b0", "$", "="}) or _capital(n) or
                _op(n, {"+"}) and j > 0 and _capital(kids[j - 1]) for j, n in enumerate(kids))   # not "x = 1 - 30%"
    if up and alone and va != 1 and (_op(left[-1], {"%", "\u00b0"}) or after and _op(after[0], {"%", "\u00b0"})):
        return ["a dash between two numbers that go up, with a percent or degree sign: a range like 90 - 100%"]
    if up and _grade_letter(kids, left, right):
        return ["a capital letter set equal to two numbers that go up: a line of a grading scale"]
    if _date(left[-5:]) or _date(right[:5]):
        return ["a date written with two slashes, like 12/21/2026, beside a dash"]
    if len(kids) == 3 and _num(a, {4}) and _num(b, {2, 4}) and int(a["v"]) in YEARS and int(b["v"]) in (int(a["v"]) + 1, (int(a["v"]) + 1) % 100):
        return ["a year, a dash and the next year: a school year like 2026-27"]
    if _num(a, {3}) and _num(b, {4}) and len(left) == 1 or _num(a, {3}) and _num(b, {4}) and not _op(left[-2], TYPED | {"+", "="}):
        return ["three digits, a dash and four digits: a phone number like 555-1234"]
    price = len(kids) > 4 and _op(kids[3], {"="}) and _op(kids[4], {"$"})                  # "K-5 = $2.50"
    if (len(kids) == 3 or price) and k == 1 and a["t"] == "id" and a["v"] == "K" and _num(b) and int(b["v"]) <= GRADES:
        return ["K, a dash and a number: a band of grades like K - 5"]
    if _section(left, right):
        return ["letters in brackets on both sides of a dash: a range of sections like 48900(a)-(e)"]
    return []


def _only_a_range(kids: list) -> list[str]:
    """The whole math is "(6 - 8)", "100 - 90 A", "9 - 5 M-F", "3 - 2 (OT)", "W-L 8-4", "A+ 97 - 100" or "95123-4567":
    two plain numbers and a dash, alone in brackets, or with only capital letters (and dashes or brackets) after or
    before them. A score, a line of a grading scale or hours, not a subtraction."""
    if len(kids) == 5 and _op(kids[0], OPEN) and _op(kids[4], CLOSE) and _pair(kids[1:4]):
        return ["two plain numbers and a dash alone in brackets, like (6 - 8): a range of ages or grades"]
    if len(kids) > 3 and _pair(kids[:3]) and _labels(kids[3:]):
        return ["two numbers with a dash, then only capital letters: a score or a range with a label, like 90-100 A or 3 - 2 (OT)"]
    if len(kids) > 4 and _pair(kids[-3:]) and _capitals_joined(kids[:-3]):
        return ["capital letters joined by a dash or a slash, then two numbers with a dash: a header and a score, like W-L 8-4"]
    rest = kids[2:]
    if len(kids) > 4 and _capital(kids[0]) and _op(kids[1], {"+"}) and (_pair(rest[:3]) and len(rest) == 3 or len(rest) == 5 and
                                                                     _op(rest[0], {"("}) and _pair(rest[1:4]) and _op(rest[4], {")"})):
        return ["a letter grade with a plus, then two numbers with a dash: a line of a grading scale, like A+ 97 - 100"]
    if len(kids) == 3 and _num(kids[0], {ZIP}) and _op(kids[1], TYPED) and _num(kids[2], {ZIP4}):
        return ["five digits, a dash and four digits: a ZIP code like 95123-4567"]
    return []


def _pair(nodes: list) -> bool:
    return len(nodes) == 3 and _num(nodes[0]) and _op(nodes[1], TYPED) and _num(nodes[2])


def _capital(node: dict) -> bool:
    return node["t"] == "id" and len(node["v"]) == 1 and node["v"].isupper()


def _labels(nodes: list) -> bool:
    """Only capital letters, typed dashes and brackets around capitals or digits, with a capital first or in brackets:
    "A", "M-F", "W", "(OT)", "(2OT)", "- W"."""
    depth, capitals = 0, 0
    for n in nodes:
        if _op(n, OPEN):
            depth += 1
        elif _op(n, CLOSE):
            depth -= 1
        elif _capital(n):
            capitals += 1
        elif not (_op(n, TYPED) or _num(n) and depth > 0):
            return False
        if depth < 0:
            return False
    return depth == 0 and capitals > 0 and not _num(nodes[0]) and not (_op(nodes[0], TYPED) and len(nodes) == 1)


def _capitals_joined(nodes: list) -> bool:
    """"W-L", "W/L", "W-L-T": capital letters with a dash or a slash between each."""
    return len(nodes) >= 3 and len(nodes) % 2 == 1 and all(_capital(n) if j % 2 == 0 else _op(n, TYPED | {"/"})
                                                            for j, n in enumerate(nodes))


def _range_equals(kids: list) -> list[str]:
    """"Ages 6-8 = $5", "Grades 3-5 = 12", "Gr 6-8 = Gym", "6-8 = 45 min", "89 - 80 = B": two numbers and a dash set
    equal to something their difference can never be: a price, a count, a name, a letter grade."""
    eq = [j for j, n in enumerate(kids) if _op(n, {"="})]
    if len(eq) != 1:
        return []
    sides = kids[:eq[0]], kids[eq[0] + 1:]
    for pair, other in (sides, sides[::-1]):
        if not _pair(pair) or not other:
            continue
        up = int(pair[0]["v"]) < int(pair[2]["v"])
        amount = other[1:] if _op(other[0], {"$"}) else other                     # "$5", "12", never "5x"
        count = len(amount) == 1 and _value(amount[0]) is not None
        named = any(n["t"] == "text" for n in other) or _capital(other[0]) and len(other) > 1 or \
            len(other) == 1 and other[0]["t"] == "id" and other[0]["v"] in GRADE_LETTERS and pair is sides[0] and \
            int(pair[0]["v"]) in GRADE_SCALE and (int(pair[2]["v"]) in GRADE_SCALE or pair[2]["v"] == "0")     # "89 - 80 = B", not a code-breaker's "12 - 7 = N"
        if up and count or named:
            return ["two numbers with a dash set equal to something their difference can never be: a range, like Ages 6-8 = $5"]
    return []


def _year_month_day(kids: list) -> list[str]:
    """"2026 - 12 - 23", "2026-12-23": a year, a month and a day joined by dashes."""
    if len(kids) == 5 and _num(kids[0], {4}) and int(kids[0]["v"]) in YEARS and _op(kids[1], TYPED) and _op(kids[3], TYPED) and \
            _num(kids[2], {2}) and int(kids[2]["v"]) in MONTHS and _num(kids[4], {2}) and int(kids[4]["v"]) in DAYS:
        return ["a year, a month and a day joined by dashes: a date like 2026-12-23"]
    return []


def _day(node: dict) -> tuple[int, int] | None:
    """A fraction typed with a slash that can be a month and a day: 12/21, 3/23."""
    if node["t"] != "frac" or node.get("bar") or not (_num(node["n"]) and _num(node["d"])):
        return None
    m, d = int(node["n"]["v"]), int(node["d"]["v"])
    return (m, d) if m in MONTHS and d in DAYS else None


def _odd_fraction(m: int, d: int) -> bool:
    """Not how a worksheet writes a fraction: over 1 (1/1), over a day like 21 or 23 (12/21, 3/23), or not in lowest
    terms over a number past 12 (12/14). 2/8 and 6/8 are common in fraction work, so lowest terms alone is no sign."""
    return d == 1 or d in ODD_DAYS or gcd(m, d) > 1 and d > 12


def _dates(kids: list) -> list[str]:
    """"12/21 - 1/1", "3/23 - 3/27": two month/day pairs with a dash, the second later (or in the next year), and at
    least one written in a way no fraction problem is."""
    if len(kids) != 3 or not _op(kids[1], TYPED):
        return []
    a, b = _day(kids[0]), _day(kids[2])
    if a is None or b is None:
        return []
    if a[1] == b[1] and a[0] > b[0] and a[1] != 1 and a[1] < LATE_DAY:
        return []                                                       # "11/13 - 2/13": fractions over one number
    later = a < b or a[0] >= 11 and b[0] <= 2
    if later and (_odd_fraction(*a) or _odd_fraction(*b)):
        return ["two dates with a dash, like 12/21 - 1/1: a break or a week, not fractions"]
    return []


def _slash_then_word(kids: list) -> list[str]:
    """"1/2 day", "3/4 cup", "8/10 FT": a number, a slash, a number and then a word is a half day or a score, but it
    would be said "one divided by two day"."""
    for j in range(len(kids) - 3):
        if _num(kids[j]) and _op(kids[j + 1], {"/"}) and _num(kids[j + 2]) and kids[j + 3]["t"] == "text":
            return ["a number, a slash, a number and a word, like 1/2 day: said as a division it would be wrong"]
    return []


def _some_numbers_named(kids: list) -> list[str]:
    """"3 kids + 1 adult" read as "three kids plus one": a word follows one number inside the math but the last number
    has none, so the word after the math was left out."""
    named = any(_num(kids[j]) and kids[j + 1]["t"] == "text" and kids[j + 1]["v"].lower() not in PLACE_WORDS
                for j in range(len(kids) - 1))
    if named and len(kids) > 2 and _num(kids[-1]) and _op(kids[-2], {"+", "-", "\u2013"}):
        return ["a word follows one number in the math but not the last one: the last word was left out"]
    return []


def _date(nodes: list) -> bool:
    return len(nodes) == 5 and all(_num(n) if j % 2 == 0 else _op(n, {"/"}) for j, n in enumerate(nodes))


def _grade_letter(kids: list, left: list, right: list) -> bool:
    """"A = 90 - 100", "93 - 100 = A": the only other things in the math are one capital letter and an equals sign."""
    rest = [n for n in kids if n is not left[-1] and n is not right[0] and not _op(n, TYPED)]
    return len(rest) == 2 and sum(_op(n, {"="}) for n in rest) == 1 and \
        any(n["t"] == "id" and len(n["v"]) == 1 and n["v"].isupper() for n in rest)


def _section(left: list, right: list) -> bool:
    def letter(nodes):
        return len(nodes) == 3 and _op(nodes[0], {"("}) and nodes[1]["t"] == "id" and len(nodes[1]["v"]) == 1 and \
            nodes[1]["v"].islower() and _op(nodes[2], {")"})
    rhs = right[1:4] if right and right[0]["t"] == "num" else right[:3]
    return len(left) >= 3 and letter(left[-3:]) and letter(rhs)


def _bracket_area_code(kids: list) -> list[str]:
    """"+49 (30) 1234-5678", "+7 (495) 123-45-67": digits in brackets, then numbers joined by dashes or dots."""
    for j in range(len(kids) - 5):
        if _op(kids[j], {"("}) and _num(kids[j + 1], AREA_CODE) and _op(kids[j + 2], {")"}) and _num(kids[j + 3], {3, 4}) \
                and _op(kids[j + 4], TYPED | {"."}) and _num(kids[j + 5]):
            return ["an area code in brackets, then numbers joined by a dash: a phone number"]
    return []


def _label_before_percent(kids: list) -> list[str]:
    """"Quizzes 30% + HW 20%", "Tests (50%) + HW (50%)": letters right before a percent are the name of a part of a grade."""
    for j in range(len(kids) - 2):
        if kids[j]["t"] != "id":
            continue
        nxt = kids[j + 1:j + 4]
        if _num(nxt[0]) and _op(nxt[1], {"%"}) or len(nxt) == 3 and _op(nxt[0], {"("}) and _num(nxt[1]) and _op(nxt[2], {"%"}):
            return ["letters right before a percent are a name, like HW 20%"]
    return []


def _price_after(kids: list) -> list[str]:
    """"Family (2 + 2) $20", "2 + 2 $20": a dollar sign right after a number or a bracket starts a price."""
    for j in range(1, len(kids)):
        if _op(kids[j], {"$"}) and (kids[j - 1]["t"] == "num" or _op(kids[j - 1], {")"})):
            return ["a dollar sign right after a number or a bracket is a price written after the math"]
    return []


def _answer_word(kids: list) -> list[str]:
    """"2 = No", "N = No", "Yes = 1", "2 = OK": the letters on one side of the only equals sign spell an answer on a form.
    Only these words: letters side by side are a product in math ("V = Bh"), so any other word may be one."""
    eq = [j for j, n in enumerate(kids) if _op(n, {"="})]
    if len(eq) != 1:
        return []
    sides = kids[:eq[0]], kids[eq[0] + 1:]
    for word, other in (sides, sides[::-1]):
        if len(word) == 1 and word[0]["t"] == "text" and word[0]["v"][:1].isupper() and word[0]["v"].lower() in ANSWERS and \
                len(other) == 1 and other[0]["t"] in ("num", "id"):
            return ["the word beside the equals sign is an answer on a form, like 2 = In"]
        if len(word) >= 2 and all(n["t"] == "id" and len(n["v"]) == 1 for n in word) and word[0]["v"].isupper() and \
                "".join(n["v"] for n in word).lower() in ANSWERS and len(other) == 1 and other[0]["t"] in ("num", "id"):
            return ["the letters beside the equals sign spell an answer on a form, like 2 = No"]
    return []


def range_in_words(items: list[dict], before: list, after: list) -> list[str]:
    """Numbers (or fractions typed with a slash, money, percents) joined only by typed dashes: a range, a score or a date
    unless the words before set it as a problem. before: the words before the math, nearest first."""
    core = [n for n in items if not _op(n, {"$", "%"})]
    if len(core) < 3 or len(core) % 2 == 0:
        return []
    for k, n in enumerate(core):
        if k % 2 and not _op(n, TYPED) or not k % 2 and not (n["t"] == "num" or n["t"] == "frac" and not n["bar"] and
                                                             n["n"]["t"] == "num" and n["d"]["t"] == "num"):
            return []
    values = [_value(n) for n in core[::2]]
    plain = len(core) == 3 and None not in values
    worded = _near_word(before) and not _told(before)
    if plain and values[0] < values[1] and worded:
        return ["two numbers with a dash that go up, with nothing setting a problem: a range, like 45 - 52"]
    told = _told(before) or _set_on_line(before)
    if plain and _grade_row(before, values):
        return ["a letter grade, then two numbers that go down on a grading scale: a line like A 100 - 90"]
    asked = _told(before, ASKS_FOR_WORK) or _set_on_line(before)
    if plain and not asked and not (before and before[0].kind == "num") and after and (_word_after(after) or
                                                  len(after) > 2 and after[0].text == "," and after[1].kind == "num" and
                                                  after[2].text in TYPED or _then_word(after)):
        return ["two numbers with a dash and a word or another pair after them: a score or hours, like 21 - 14 Lions"]
    if plain and not told and len(before) > 2 and before[0].text == "," and before[1].kind == "num" and before[2].text in TYPED:
        return ["two numbers with a dash after another pair and a comma: a list of scores, like 25 - 20, 23 - 25"]
    if _near_word(before) and not _lead(before):
        return ["numbers joined only by dashes, after words that set no problem: a range, a score or dates"]
    return []


def _grade_row(before: list, values: list) -> bool:
    """"A 100 - 90", "F 59 - 0": a capital grade letter alone before two numbers that go down on a grading scale."""
    return bool(before) and before[0].kind == "word" and before[0].text in GRADE_LETTERS and values[0] > values[1] and \
        values[0] in GRADE_SCALE and (values[1] in GRADE_SCALE or values[1] == 0)


def _word_after(after: list) -> bool:
    """"21 - 14 Lions", "9 - 5 daily", but not "12 - 7 equals"."""
    if after[0].kind != "word" or len(after[0].text) == 1:
        return False
    word = after[0].text.lower()
    asks = len(after) > 1 and after[1].text.lower() in ASKING and (len(after) == 2 or after[2].text == "?")   # "15 - 8 is what?"
    return word not in AFTER_SUM or len(after) > 1 and after[1].kind == "word" and not asks


def _then_word(after: list) -> bool:
    """"9 - 5 (Mon)", "21 - 14: Lions", "9 - 5, daily", "90 - 100: A": a bracket or a stop, then a word (or a capital
    letter after a colon)."""
    if len(after) < 2 or after[1].kind != "word":
        return False
    return after[0].text in ("(", "[", ":", ";", ",") and len(after[1].text) > 1 or \
        after[0].text == ":" and len(after[1].text) == 1 and after[1].text.isupper()


def _set_on_line(before: list) -> bool:
    """"Solve: 15 - 8, 12 - 7, 9 - 4": past the other sums of a list, the first word on the line sets the problem."""
    for w in before:
        if w.kind == "num" or w.text in TYPED or w.text in (",", ";", ":", "/", "$", "%"):
            continue
        return w.kind == "word" and w.text.lower() in SETS_A_LIST
    return False


def _near_word(before: list) -> bool:
    """A word is the nearest thing before the math (past a colon, a comma, a dot or a dash), not another sum on the
    same line of a worksheet ("1. 5 + 3    2. 6 - 2")."""
    for w in before[:3]:
        if w.kind == "word":
            return True
        if w.text not in (":", ",", ".") and w.text not in TYPED:
            return False
    return False


def _words(before: list) -> list:
    return [w for w in before[:4] if w.kind == "word"]


def _told(before: list, words=LEADS) -> bool:
    """A word that sets a sum to work on (one of words), or an item number ("1.", "b)"), stands right before the math."""
    if len(before) > 1 and before[0].kind == "word" and len(before[0].text) == 1 and before[1].text.lower() in words:
        return True                                                     # "Part A 12 - 7", "Problem B: 9 - 5"
    if len(before) > 1 and before[0].text in (".", ")") and (before[1].kind == "num" or before[1].kind == "word" and
                                                             len(before[1].text) == 1 and before[1].text not in PAGE):
        return True
    near = before[0] if before and before[0].kind == "word" else before[1] if len(before) > 1 and before[0].text in (":", ".") and \
        before[1].kind == "word" else None
    if near is None:
        return False
    word = near.text.lower()
    if word == "of" and len(before) > 1 and before[1].text.lower() in OF_A_SUM:
        return True                                                     # "Find the value of 20 - 4 - 3"
    return word in words or word in IS and any(w.text.lower() in ASKING for w in _words(before)[1:3])


def _lead(before: list) -> bool:
    """Nothing before the math on its line, an item number, the letter of a choice, or a word that sets a problem."""
    if not before:
        return True
    if before[0].kind == "word" and len(before[0].text) == 1 and (len(before) == 1 or before[1].kind != "word" and
                                                                  before[1].text not in TYPED):
        return True
    return _told(before)
