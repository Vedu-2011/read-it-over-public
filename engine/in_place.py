"""Pages without tags are read in the order the file draws them. Some tests draw their question numbers last, so "15"
would be read after answer D. Such a number is read just before its question instead (fh7 job 050, strict read 13).

Only the tags change place; nothing the page draws does. It is done only where the place is plain to see: a number of
one to three digits drawn by itself, with nothing to its left and no other number right above or under it, and one line
of words close on its right that starts with a capital letter and a text block of its own. Everything else keeps the order of the file."""
from __future__ import annotations

from .glyphs import PageContent
from .rules import vbox

REACH = 3.0        # em: how far right of the number its question may start
CLEAR = 3.0        # em: this much paper left of the number must be empty
SAME_LINE = 0.35   # share of the lower of the two heights that the number and the words have in common
TOUCHES = 0.1      # ... or only this much (a number set a little lower than its question), when every other line is
FARTHER = 1.5      # at least this many times as far away
STACK = 2.5        # em: numbers this near above each other are a column of a table or an axis
ONE_LINE = 0.15    # em: marks whose feet are this near stand on one line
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
        first = _question(marks, number)
        if first is not None and first.i in drawn_in and first.i not in owners and starts[drawn_in[first.i]] == first.i \
                and after.get(number[-1].i) != first.i:
            found.append((group, number, first))
    found = [f for f in found if not any(_stacked(f[1], other) for other in alone if other is not f[1])]
    if not _go_down_the_page(found):
        return {}
    return {g.i: first.i for group, _, first in found for g in group}


def _is_number(glyphs: list, owners: dict, drawn_in: dict) -> bool:
    if not glyphs or any(g.i in owners or g.i not in drawn_in or not g.visible or g.ch is None for g in glyphs):
        return False
    text = "".join(g.ch for g in glyphs)
    digits = text[:-1] if text.endswith(AFTER_NUMBER) else text
    return digits.isascii() and digits.isdigit() and len(digits) <= MOST_DIGITS and digits[0] != "0" \
        and all(abs(g.origin[1] - glyphs[0].origin[1]) <= ONE_LINE * g.size for g in glyphs)


def _stacked(a: list, b: list) -> bool:
    """Is number b right above or under number a, as in a table or beside an axis?"""
    em, down = a[0].size, abs(a[0].origin[1] - b[0].origin[1])
    return down <= STACK * em and vbox(a[0]).x0 <= vbox(b[-1]).x1 + em and vbox(b[0]).x0 <= vbox(a[-1]).x1 + em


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
