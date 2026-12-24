"""Pages without tags are read in the order the file draws them. Some tests draw their question numbers last, so "15"
would be read after answer D. Such a number is read just before its question instead (fh7 job 050, strict read 13).

Only the tags change place; nothing the page draws does. It is done only where the place is plain to see: a number of
one to three digits drawn after its question, by itself in a small box of its own (a bare number may be a side, a tick or a cell of a table: two reviewer
rounds found such numbers moved), with nothing to its left and no other number right above or under it, and one line
of words close on its right that starts with a capital letter and a text block of its own. Everything else keeps the order of the file."""
from __future__ import annotations

from .glyphs import PageContent
from .rules import vbox

REACH = 3.0        # em: how far right of the number its question may start
CLEAR = 3.0        # em: this much paper left of the number must be empty
SAME_LINE = 0.35   # share of the lower of the two heights that the number and the words have in common
TOUCHES = 0.1      # ... or only this much (a number set a little lower than its question), when every other line is
FARTHER = 1.5      # at least this many times as far away
GUTTER = 1.2       # em: more room than this after a mark is the way to the other column
STACK = 2.5        # em: numbers this near above each other are a column of a table or an axis
ONE_LINE = 0.15    # em: marks whose feet are this near stand on one line
BAR = 6.0          # em: a drawn line no longer than this right above or under the number is the bar of a sum or a fraction
BAR_NEAR = 0.8     # em: ... when it is this near
BOX = 2.5          # em: the box behind a question number is no wider and no taller than this
FLAT = 0.2         # em: ... and no thicker than this; a box behind the number is no bar
DIGITS = set("0123456789")
MOST_DIGITS = 3
AFTER_NUMBER = (".", ")")


def numbers_before_questions(page: PageContent, owners: dict[int, int], drawn_in: dict[int, int]) -> dict[int, int]:
    """{glyph of a question number: the first letter of its question}, for the numbers the file draws out of place.
    owners: the glyphs that belong to a formula. drawn_in: the text block (BT to ET) of every glyph in the page's own
    content that is not decoration."""
    marks = [g for g in page.glyphs if g.visible and g.ch is not None and g.ch.strip()]
    own = [g for g in marks if g.i in drawn_in]
    starts, by_op = {}, {}
    for g in own:
        starts.setdefault(drawn_in[g.i], g.i)
    for g in page.glyphs:
        if g.op.stream == ():
            by_op.setdefault(g.op.index, []).append(g)
    after = {a.i: b.i for a, b in zip(own, own[1:])}
    found, alone = [], []
    for group in by_op.values():
        number = [g for g in group if g.ch is None or g.ch.strip()]
        if not _is_number(number, owners, drawn_in):
            continue
        alone.append(number)
        if not _in_its_box(page, marks, number):
            continue
        first = _question(marks, number)
        if first is not None and first.i < number[0].i and first.i in drawn_in and first.i not in owners and starts[drawn_in[first.i]] == first.i \
                and after.get(number[-1].i) != first.i:
            found.append((group, number, first))
    found = [f for f in found if not _in_a_stack(page, marks, f[1])]
    if not _go_down_the_page(found) or not all(_in_order(f[1], alone) for f in found):
        return {}
    return {g.i: first.i for group, _, first in found for g in group}


def _is_number(glyphs: list, owners: dict, drawn_in: dict) -> bool:
    if not glyphs or any(g.i in owners or g.i not in drawn_in or not g.visible or g.ch is None for g in glyphs):
        return False
    text = "".join(g.ch for g in glyphs)
    digits = text[:-1] if text.endswith(AFTER_NUMBER) else text
    return digits.isascii() and digits.isdigit() and len(digits) <= MOST_DIGITS and digits[0] != "0" \
        and all(abs(g.origin[1] - glyphs[0].origin[1]) <= ONE_LINE * g.size for g in glyphs)


def _in_its_box(page: PageContent, marks: list, number: list) -> bool:
    """Is there a small painted box behind the number that holds nothing else?"""
    em, mine = number[0].size, {g.i for g in number}
    x0, y0, x1, y1 = vbox(number[0]).x0, vbox(number[0]).y0, vbox(number[-1]).x1, vbox(number[0]).y1
    for ln in page.lines:
        a, b, c, d = ln.bbox
        if ln.kind == "shape" and ln.visible and a <= x0 and b <= y0 and c >= x1 and d >= y1 and c - a <= BOX * em and d - b <= BOX * em \
                and not any(g.i not in mine and a <= vbox(g).cx <= c and b <= vbox(g).cy <= d for g in marks):
            return True
    return False


def _in_a_stack(page: PageContent, marks: list, number: list) -> bool:
    """Is something right above or under the number, as in a table, a sum in columns, a fraction or beside an axis?"""
    em, foot, mine = number[0].size, number[0].origin[1], {g.i for g in number}
    x0, x1 = vbox(number[0]).x0, vbox(number[-1]).x1
    if any(g.i not in mine and ONE_LINE * em < abs(g.origin[1] - foot) <= STACK * em and vbox(g).x0 <= x1 + em * (g.ch in DIGITS)
           and vbox(g).x1 >= x0 - em * (g.ch in DIGITS) for g in marks):
        return True
    return any(ln.visible and ln.bbox[3] - ln.bbox[1] <= FLAT * em and ln.bbox[0] < x1 and ln.bbox[2] > x0 and ln.bbox[2] - ln.bbox[0] <= BAR * em
               and -BAR_NEAR * em <= ln.bbox[1] - foot <= (1 + BAR_NEAR) * em for ln in page.lines)


def _in_order(number: list, alone: list) -> bool:
    """Every lone number in the same column goes up down the page too: the numbers of an axis go the other way."""
    value = lambda n: int("".join(g.ch for g in n if g.ch.isdigit()))
    em = number[0].size
    return all((value(number) - value(other)) * (number[0].origin[1] - other[0].origin[1]) < 0 for other in alone
               if other is not number and min(abs(vbox(other[0]).x0 - vbox(number[0]).x0), abs(vbox(other[-1]).x1 - vbox(number[-1]).x1)) <= em / 2)


def after_the_question(page: PageContent, plan) -> None:
    """What was to be read after a number that moves (a drawing beside it) is read after its question's line."""
    for i, first in plan.before.items():
        waiting = plan.after.pop(i, None)
        if waiting:
            g = page.glyphs[first]
            line = [h for h in page.glyphs[first:] if h.op.stream == () and h.i not in plan.owners and h.i not in plan.before
                    and h.visible and (h.ch or "").strip() and abs(h.origin[1] - g.origin[1]) <= ONE_LINE * g.size]
            line = line[:next((k for k, (a, b) in enumerate(zip(line, line[1:]), 1) if not -a.size <= b.bbox[0] - a.bbox[2] <= GUTTER * a.size), None)]
            plan.after.setdefault(line[-1].i, []).extend(waiting)


def _question(marks: list, number: list):
    """The first letter of the one line of words right of the number, or None when it is not plain."""
    x0, x1 = min(vbox(g).x0 for g in number), max(vbox(g).x1 for g in number)
    y0, y1, em = vbox(number[0]).y0, vbox(number[0]).y1, max(g.size for g in number)
    mine = {g.i for g in number}
    row = []
    for g in marks:
        b = vbox(g)
        common = min(y1, b.y1) - max(y0, b.y0)
        if g.i in mine or common <= 0:
            continue
        if b.x0 < x1 and b.x1 > x0 - CLEAR * em:            # something stands left of the number, or on it
            return None
        if b.x0 >= x1:
            row.append((b.x0, common / max(min(y1 - y0, b.y1 - b.y0), 1e-6), g))
    if not row:
        return None
    row.sort(key=lambda r: r[0])
    left, share, first = row[0]
    if left - x1 > REACH * em or share < TOUCHES or not first.ch.isupper():
        return None
    middle = (vbox(first).y0 + vbox(first).y1 - y0 - y1) / 2
    if share < SAME_LINE and any(abs(vbox(g).y0 + vbox(g).y1 - y0 - y1) / 2 < FARTHER * abs(middle) for g in marks
                                 if g.i not in mine and abs(g.origin[1] - first.origin[1]) > ONE_LINE * first.size):
        return None
    line = [g for _, _, g in row if abs(g.origin[1] - first.origin[1]) <= ONE_LINE * first.size]
    other = [g for x, _, g in row if abs(g.origin[1] - first.origin[1]) > ONE_LINE * first.size and x < left + REACH * em]
    return first if not other and sum(g.ch.isalpha() for g in line) >= 6 else None


def _go_down_the_page(found: list) -> bool:
    """No question gets two numbers, and in one column a lower number is a bigger one, as questions are."""
    if len({first.i for _, _, first in found}) < len(found):
        return False
    rows = [(number[0].bbox[0], number[0].origin[1], int("".join(g.ch for g in number if g.ch.isdigit())), number[0].size)
            for _, number, _ in found]
    return all(a[2] < b[2] for a in rows for b in rows if abs(a[0] - b[0]) <= 2 * a[3] and a[1] > b[1])
