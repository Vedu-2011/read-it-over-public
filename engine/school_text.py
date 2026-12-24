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

TYPED = set("-\u2010\u2011\u2013")
YEARS = range(1900, 2100)
GRADES = 12                  # "K - 5" ... "K - 12"
AREA_CODE = range(1, 5)      # digits inside the brackets of "+49 (30) 1234-5678", "(495) 123-45-67"
# Words that set a sum to work on: with one of these right before it, "9 - 5" is a problem, not a range or a score.
LEADS = {"subtract", "subtracting", "solve", "find", "compute", "calculate", "evaluate", "simplify", "estimate", "write",
         "rewrite", "show", "check", "model", "use", "try", "add", "work", "answer", "expression", "difference", "problem",
         "what", "whats", "equals"}
ASKING = {"what", "how"}     # "What is 9 - 5?"
IS = {"is", "are", "was", "were"}
ANSWERS = {"yes", "no", "ok", "go", "up", "on", "off", "maybe", "true", "false", "none", "other", "never", "always"}


def _op(node: dict, signs) -> bool:
    return node["t"] == "op" and node["v"] in signs


def _num(node: dict, digits=None) -> bool:
    return node["t"] == "num" and node["v"].isdigit() and (digits is None or len(node["v"]) in digits)


def _value(node: dict) -> float | None:
    try:
        return float(node["v"].replace(",", "")) if node["t"] == "num" else None
    except ValueError:
        return None


def school_row(row: dict) -> list[str]:
    kids = row["c"]
    out = []
    for k, node in enumerate(kids):
        if _op(node, TYPED):
            out += _dash(kids, k)
    out += _bracket_area_code(kids) + _label_before_percent(kids) + _price_after(kids) + _answer_word(kids)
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
    if up and len(left) > 1 and _op(left[-2], {"$"}):
        return ["two amounts of money with a dash, like $5 - $10: a price range, not a subtraction"]
    after = right[1:] if right[0] is b else right[2:]
    if up and (_op(left[-1], {"%", "\u00b0"}) or after and _op(after[0], {"%", "\u00b0"})):
        return ["a dash between two numbers that go up, with a percent or degree sign: a range like 90 - 100%"]
    if up and _grade_letter(kids, left, right):
        return ["a capital letter set equal to two numbers that go up: a line of a grading scale"]
    if _date(left[-5:]) or _date(right[:5]):
        return ["a date written with two slashes, like 12/21/2026, beside a dash"]
    if _num(a, {4}) and _num(b) and int(a["v"]) in YEARS and int(b["v"]) in (int(a["v"]) + 1, (int(a["v"]) + 1) % 100):
        return ["a year, a dash and the next year: a school year like 2026-27"]
    if _num(a, {3}) and _num(b, {4}) and len(left) == 1 or _num(a, {3}) and _num(b, {4}) and not _op(left[-2], TYPED | {"+", "="}):
        return ["three digits, a dash and four digits: a phone number like 555-1234"]
    if len(kids) == 3 and k == 1 and a["t"] == "id" and a["v"] == "K" and _num(b) and int(b["v"]) <= GRADES:
        return ["K, a dash and a number: a band of grades like K - 5"]
    if _section(left, right):
        return ["letters in brackets on both sides of a dash: a range of sections like 48900(a)-(e)"]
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
    if plain and values[0] < values[1] and not _told(before):
        return ["two numbers with a dash that go up, with nothing setting a problem: a range, like 45 - 52"]
    if not _lead(before):
        return ["numbers joined only by dashes, after words that set no problem: a range, a score or dates"]
    return []


def _words(before: list) -> list:
    return [w for w in before[:4] if w.kind == "word"]


def _told(before: list) -> bool:
    """A word that sets a sum to work on, or an item number ("1.", "b)"), stands right before the math."""
    if len(before) > 1 and before[0].text in (".", ")") and (before[1].kind == "num" or before[1].kind == "word" and len(before[1].text) == 1):
        return True
    near = before[0] if before and before[0].kind == "word" else before[1] if len(before) > 1 and before[0].text == ":" and \
        before[1].kind == "word" else None
    if near is None:
        return False
    word = near.text.lower()
    return word in LEADS or word in IS and any(w.text.lower() in ASKING for w in _words(before)[1:3])


def _lead(before: list) -> bool:
    """Nothing before the math on its line, an item number, the letter of a choice, or a word that sets a problem."""
    if not before:
        return True
    if before[0].kind == "word" and len(before[0].text) == 1 and (len(before) == 1 or before[1].kind != "word"):
        return True
    return _told(before)
