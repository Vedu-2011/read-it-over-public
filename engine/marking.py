"""Rewrite one page's content stream so every piece of text sits in a marked-content sequence with an MCID.

Nothing that draws is changed: the only new operators are BDC/EMC, and a text-show operator is split in two only
where a formula starts or ends inside it (consecutive Tj/TJ operators draw exactly what one would).
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field, replace
from decimal import Decimal

from pypdf.generic import (ArrayObject, ByteStringObject, DictionaryObject, FloatObject, NameObject, NumberObject,
                           TextStringObject)

from .glyphs import PageContent, _string_bytes

SHOW_OPS = (b"Tj", b"TJ", b"'", b'"')
MC_OPS = (b"BDC", b"BMC", b"EMC")


@dataclass
class Unit:
    """One marked-content sequence we added: its MCID and who owns it."""
    mcid: int
    owner: tuple          # ("f", formula) | ("t", text_block, part) | ("x", op_index) for a form XObject |
                          # ("n", first letter of the question) for a question number read before its question
    block: int            # BT...ET block number (-1 outside text)
    then: tuple = ()      # formulas read right after this unit (their host glyph ends it)
    glyphs: tuple = ()    # the questions' first letters this unit draws


class OurProps(DictionaryObject):
    """The property list of a marked piece written here, told apart from any the page already had."""


@dataclass
class PagePlan:
    owners: dict[int, int]                         # page glyph index -> formula index
    bars: dict[int, tuple[int, int]]               # path start op index -> (paint op index, formula index)
    form_names_with_text: set[str] = field(default_factory=set)
    after: dict[int, list[int]] = field(default_factory=dict)  # host glyph index -> formulas read right after it
    before: dict[int, int] = field(default_factory=dict)  # glyph of a question number -> first letter of its question
    words: dict[int, str] = field(default_factory=dict)         # formula -> what it says; these are put in one piece


class ExactFloat(FloatObject):
    """pypdf writes floats with 8 significant digits (1017.599976 -> 1017.59998). Write the shortest text that
    reads back as the very same number, so rewriting a content stream moves nothing at all."""

    def myrepr(self) -> str:
        text = format(Decimal(repr(float(self))), "f")
        return text[:-2] if text.endswith(".0") else text

    def write_to_stream(self, stream, encryption_key=None) -> None:
        stream.write(self.myrepr().encode("ascii"))


def exact_numbers(ops: list) -> list:
    """Same operators, with every float operand (also inside TJ arrays) written exactly."""
    def conv(v):
        if isinstance(v, FloatObject) and not isinstance(v, ExactFloat):
            return ExactFloat(float(v))
        if isinstance(v, ArrayObject):
            return ArrayObject([conv(x) for x in v])
        return v
    return [([conv(v) for v in operands] if isinstance(operands, list) else operands, op) for operands, op in ops]


def text_blocks(ops: list, page: PageContent) -> dict[int, int]:
    """The text block (BT to ET, counted as mark_page counts them) of every glyph mark_page can put in a tag."""
    flags, block, blocks = artifact_flags(ops), -1, {}
    for index, (_, op) in enumerate(ops):
        block += op == b"BT"
        blocks[index] = block
    return {g.i: blocks[g.op.index] for g in page.glyphs if g.op.stream == () and not flags[g.op.index]}


def artifact_flags(ops) -> list[bool]:
    """For each operator: is it inside an /Artifact marked-content sequence?"""
    flags, stack = [], []
    for operands, op in ops:
        if op in (b"BDC", b"BMC"):
            stack.append(bool(operands) and operands[0] == "/Artifact")
            flags.append(any(stack))
        elif op == b"EMC":
            flags.append(any(stack))
            if stack:
                stack.pop()
        else:
            flags.append(any(stack))
    return flags


def mark_page(ops: list, page: PageContent, plan: PagePlan) -> tuple[list, list[Unit]]:
    """Return the new operator list and the marked units in content order."""
    by_op: dict[int, list] = {}
    for g in page.glyphs:
        if g.op.stream == ():
            by_op.setdefault(g.op.index, []).append(g)
    artifact = artifact_flags(ops)
    out: list = []
    units: list[Unit] = []
    state = {"open": None, "block": -1, "next": 0, "part": 0}
    then_by_owner: dict[tuple, tuple] = {}
    questions = set(plan.before.values())
    owners = _with_spaces(by_op, plan, artifact)

    def close():
        if state["open"] is not None:
            out.append(([], b"EMC"))
            state["open"] = None

    def open_(owner: tuple):
        if state["open"] == owner:
            return
        close()
        mcid = state["next"]
        state["next"] += 1
        tag = "/Formula" if owner[0] == "f" else "/P"
        out.append(([NameObject(tag), OurProps({NameObject("/MCID"): NumberObject(mcid)})], b"BDC"))
        units.append(Unit(mcid, owner, state["block"] if owner[0] != "x" else -1))
        state["open"] = owner

    bar_end: dict[int, int] = {}
    for index, (operands, op) in enumerate(ops):
        if op in MC_OPS:
            close()
            out.append((operands, op))
        elif op == b"BT":
            close()
            state["block"] += 1
            state["part"] = 0
            out.append((operands, op))
        elif op == b"ET":
            close()
            out.append((operands, op))
        elif op in SHOW_OPS and index in by_op and not artifact[index]:
            text_owner = _text_owners(by_op[index], plan, owners, state, then_by_owner)
            shown = _split_show(operands, op, by_op[index], owners, text_owner)
            last = {owner: k for k, (owner, _) in enumerate(shown)}
            for k, (owner, piece) in enumerate(shown):
                open_(owner)
                units[-1].glyphs += tuple(g.i for g in by_op[index] if g.i in questions and text_owner.get(g.i) == owner)
                out.append(piece)
                if owner in then_by_owner and last[owner] == k:     # its host glyph ends here: its formulas come next
                    units[-1].then = units[-1].then + then_by_owner.pop(owner)
        elif index in plan.bars and not artifact[index]:
            close()
            end, formula = plan.bars[index]
            bar_end[end] = formula
            open_(("f", formula))
            out.append((operands, op))
            if index == end:
                close()
        elif index in bar_end:
            out.append((operands, op))
            del bar_end[index]
            close()
        elif op == b"Do" and operands and str(operands[0]) in plan.form_names_with_text and not artifact[index] \
                and state["open"] is None:
            open_(("x", index))
            out.append((operands, op))
            close()
        else:
            out.append((operands, op))
    close()
    return _one_piece_each(out, units, plan.words, page, plan.owners)


def _one_piece_each(out: list, units: list[Unit], words: dict[int, str], page: PageContent,
                    owners: dict[int, int]) -> tuple[list, list[Unit]]:
    """Join the pieces of every formula that can be joined, and number the pieces that are left 0, 1, 2 ... again."""
    pieces: dict[int, list[int]] = {}
    for u in units:
        if u.owner[0] == "f" and u.owner[1] in words:
            pieces.setdefault(u.owner[1], []).append(u.mcid)
    out, joined = join_pieces(out, pieces, words, page, on_two_lines(page, owners))
    gone = {m for j in joined.values() for m in j.gone}
    if gone:
        units = [u for u in units if u.mcid not in gone]
        number = {u.mcid: n for n, u in enumerate(units)}
        for operands, op in out:
            if op == b"BDC" and len(operands) > 1 and isinstance(operands[1], OurProps):
                operands[1][NameObject("/MCID")] = NumberObject(number[int(operands[1]["/MCID"])])
        for u in units:
            u.mcid = number[u.mcid]
    return exact_numbers(out), units


# ------------------------------------------------------------------ one marked piece for a formula drawn in parts
# A stacked fraction is drawn as a top, a bottom and a line. Apple's PDFKit (Preview) hands over the words of a Formula
# tag only when the tag holds exactly one marked piece, so the parts are put in one piece where that is safe:
#     /Formula <</MCID 7>> BDC  /Span <</ActualText (three fourths)>> BDC  ...the same drawing...  EMC EMC
# The Span stops PDFKit from listing "3, 8" under the fraction as well, and it gives a viewer that knows no tags the
# words. It is written only where a line is drawn in the piece: with letters alone (a power, a root made of letters)
# PDFKit then drops the whole formula, words and all (docs/evidence/FRACTION-TAGS.md), and never where a mark of the
# file's own would hide the words and the letters from Chrome (_room_for_words). No drawing command is moved or
# changed. The parts are joined only when nothing else is drawn or marked between them; otherwise they stay as they were.
# Word marks the line of a fraction as decoration (/Artifact) and draws it between the parts. That mark is taken off when
# the reading says every line in it is this formula's own: decoration may not sit inside a tagged piece.

@dataclass(frozen=True)
class Joined:
    mcid: int                   # the piece the formula has now
    gone: tuple[int, ...]       # the MCIDs no piece uses any more


TEXT = {b"BT": b"ET"}                       # these pairs must nest with marked pieces (ISO 32000-2, 14.6)
TEXT_AND_STATE = {b"q": b"Q", **TEXT}       # these need not, and InDesign's do not; they do here wherever they can


def on_two_lines(page: PageContent, owners: dict[int, int]) -> set[int]:
    """The formulas with letters at more than one height, as a fraction or a power has."""
    height: dict[int, tuple] = {}       # formula -> (its first letter's direction, how high that letter stands)
    out = set()
    for i, f in owners.items():
        g = page.glyphs[i]
        a, b = height[f][0] if f in height else (g.matrix[0], g.matrix[1])
        high = (a * g.origin[1] - b * g.origin[0]) / (math.sqrt(a * a + b * b) or 1.0)
        if abs(high - height.setdefault(f, ((a, b), high))[1]) > 0.1:
            out.add(f)
    return out


def join_pieces(ops: list, pieces: dict[int, list[int]], words: dict[int, str], page: PageContent,
                high: set[int] = frozenset(), bars: dict[int, int] | None = None) -> tuple[list, dict[int, Joined]]:
    """pieces: formula -> the MCIDs of its pieces; high: on_two_lines; bars: id() of the operator that paints a line of a
    formula -> that formula. A formula on one line that is one piece already is left as it is. Returns (new operators,
    {formula: how it was joined})."""
    pieces = {f: ids for f, ids in pieces.items() if len(ids) > 1 or (f in high and ids)}
    if not pieces:
        return ops, {}
    at: dict[int, list[tuple[int, int]]] = {}
    stack: list[tuple[int, int | None]] = []
    for i, (operands, op) in enumerate(ops):
        if op in (b"BDC", b"BMC"):
            props = operands[1] if op == b"BDC" and len(operands) > 1 else None
            stack.append((i, _whole(props["/MCID"]) if isinstance(props, DictionaryObject) and "/MCID" in props else None))
        elif op == b"EMC" and stack:
            start, mcid = stack.pop()
            if mcid is not None:
                at.setdefault(mcid, []).append((start, i))
    before: dict[int, list] = {}
    after: dict[int, list] = {}
    drop: set[int] = set()
    joined: dict[int, Joined] = {}
    cuts = _text_cuts(ops, page)
    for f, ids in pieces.items():
        if any(len(at.get(m, ())) != 1 for m in ids):
            continue
        spans = sorted((*at[m][0], m) for m in ids)
        drawn = [s for s in spans if any(ops[k][1] in SHOW_OPS for k in range(s[0], s[1]))]
        lines = [s for s in spans if s not in drawn]
        own = _own_lines(ops, spans, f, bars or {})
        region = _around(ops, spans, cuts, own)
        if region is None and drawn and lines:      # the line of the fraction is drawn somewhere else on the page: it
            spans, own = drawn, _own_lines(ops, drawn, f, bars or {})       # is decoration, the words say it
            region = _around(ops, drawn, cuts, own)
        else:
            lines = []
        props = _shared_props(ops, spans)
        if region is None or props is None:
            continue
        line = any(op in PAINT and op != b"n" for _, op in ops[region[0]:region[1]])
        if not line and len(ids) == 1:              # a power in one piece: Preview hands its words over as it is
            continue
        kept = spans[0][2]
        props[NameObject("/MCID")] = NumberObject(kept)
        says = ([NameObject("/Span"), DictionaryObject({NameObject("/ActualText"): TextStringObject(words[f])})], b"BDC")
        opened, closed = [([NameObject("/Formula"), props], b"BDC")], [([], b"EMC")]
        room = _room_for_words(ops, region[0], region[1], {k for s in (*spans, *own) for k in s[:2]}) if line else None
        if room == region[:2]:
            opened, closed = [*opened, says], closed * 2
        elif room is not None:
            before[room[0]], after[room[1]] = [says], [([], b"EMC")]
        for run, k, marks, cut in ((before, region[0], opened, region[2]), (after, region[1], closed, region[3])):
            # a cut is ET BT ...: the mark goes between the two blocks, or it would open in one and close out of it
            run[k] = marks if cut is None else [cut[0], *marks, *cut[1:]]
        for start, end, *_ in (*spans, *own):
            drop.update((start, end))
        for start, _, _ in lines:
            ops = ops[:start] + [([NameObject("/Artifact")], b"BMC")] + ops[start + 1:]
        joined[f] = Joined(kept, tuple(m for m in ids if m != kept))
    out = []
    for i, item in enumerate(ops):
        out.extend(before.get(i, ()))
        if i not in drop:
            out.append(item)
        out.extend(after.get(i, ()))
    return out, joined


def _room_for_words(ops: list, first: int, last: int, gone: set[int]) -> tuple[int, int] | None:
    """(first, last operator the ActualText may stand round) in a run of operators; gone: marks that are taken out of it.
    Chrome's PDFium looks at the innermost mark round the letters. When that is one of the file's own (/PlacedPDF /MC0 BDC
    or /PlacedGraphic BMC, from InDesign) it can give neither our words nor the letters, so the words go inside a mark
    that holds the whole formula. None when that is not enough: the letters are given as they always were."""
    whole = first, last
    for _ in range(8):                              # files have one or two of these, one in another
        stack, marks = [], []                       # marks that are open; the outermost ones, (opens, closes)
        hidden, blocks, crosses = False, 0, False   # letters in a mark; open text blocks; a block that opens further left
        for i in range(first, last + 1):
            op = ops[i][1]
            if i in gone:
                continue
            if op in (b"BDC", b"BMC"):
                stack.append(i)
            elif op == b"EMC":
                if not stack:
                    return None
                start = stack.pop()
                if not stack:
                    marks.append((start, i))
            elif op in SHOW_OPS:
                hidden = hidden or bool(stack)
            elif op in (b"BT", b"ET"):
                blocks += 1 if op == b"BT" else -1
                crosses = crosses or blocks < 0
        if stack:
            return None
        if not hidden:
            return (first, last) if (first, last) == whole or not (crosses or blocks) else None
        start, end = marks[0]
        around = (*range(first, start), *range(end + 1, last + 1))
        if any(_draws_or_marks(ops[i][1]) for i in around if i not in gone):
            return None
        first, last = start + 1, end - 1
    return None


def _shared_props(ops: list, spans: list) -> OurProps | None:
    """What the pieces say about themselves besides their number, when they all say the same. Only a language may differ:
    it is left out then, because the words in the Alt are the app's own."""
    found = [{k: v for k, v in ops[start][0][1].items() if k != "/MCID"} for start, _, _ in spans]
    if any(f.get("/Lang") != found[0].get("/Lang") for f in found):
        for f in found:
            f.pop("/Lang", None)
    return OurProps(found[0]) if all(f == found[0] for f in found) else None


def _own_lines(ops: list, spans: list, f: int, bars: dict[int, int]) -> list[tuple[int, int]]:
    """The /Artifact marks between the pieces that hold lines of formula f and nothing else: (where each opens, closes)."""
    out, start, lines = [], None, 0
    held = {k for a, b, _ in spans for k in range(a, b + 1)}
    for i in range(spans[0][0], spans[-1][1]):
        operands, op = ops[i]
        if start is None:
            if i not in held and op in (b"BDC", b"BMC") and operands and operands[0] == "/Artifact":
                start, lines = i, 0
            elif i not in held and op in PAINT and op != b"n" or op in SHOW_OPS and i not in held:
                break                                       # something else is drawn here: there will be no one piece
        elif op == b"EMC":
            if lines:
                out.append((start, i))
            start = None
        elif bars.get(id(ops[i])) == f:
            lines += 1
        elif i in held or _draws_or_marks(op):              # the mark holds more than the lines
            break
    return out


def _around(ops: list, spans: list, cuts: dict, own: list = ()) -> tuple | None:
    """(first operator, last operator, what to write before the first, what to write after the last) for the smallest run
    that holds every piece and opens and closes its text blocks and q ... Q pairs itself. A text block that also holds
    other words is closed and opened again at the edge of the run. None when anything else is drawn or marked in it."""
    inside = {k for start, end, _ in spans for k in range(start + 1, end)}
    edges = {k for start, end, _ in spans for k in (start, end)}
    edges.update(k for start, end in own for k in range(start, end + 1))
    if not _nothing_in(ops[i] for i in range(spans[0][0], spans[-1][1]) if i not in inside and i not in edges):
        return None
    return _balanced(ops, spans, cuts, TEXT_AND_STATE) or _balanced(ops, spans, cuts, TEXT)


def _nothing_in(ops) -> bool:
    """These operators draw nothing and mark nothing but an empty piece with no tag (InDesign writes /PlacedGraphic BMC
    EMC before a line)."""
    open_ = 0
    for operands, op in ops:
        if op in (b"BMC", b"BDC"):
            if op == b"BDC" and not (isinstance(operands[-1], DictionaryObject) and "/MCID" not in operands[-1]):
                return False
            open_ += 1
        elif op == b"EMC":
            open_ -= 1
            if open_ < 0:
                return False
        elif _draws_or_marks(op):
            return False
    return open_ == 0


def _balanced(ops: list, spans: list, cuts: dict, opens: dict) -> tuple | None:
    closes = {closer: opener for opener, closer in opens.items()}
    first, last = spans[0][0], spans[-1][1]
    open_, missing = [], []                 # openers with no closer yet; closers whose opener is further left
    for i in range(first, last + 1):
        op = ops[i][1]
        if op in opens:
            open_.append(op)
        elif op in closes:
            if not open_:
                missing.append(closes[op])
            elif open_.pop() != closes[op]:
                return None
    left = _reach(ops, first, -1, missing, closes, cuts)
    right = _reach(ops, last, 1, [opens[op] for op in reversed(open_)], opens, cuts)
    return None if left is None or right is None else (left[0], right[0], left[1], right[1])


def _reach(ops: list, i: int, step: int, wanted: list, pairs: dict, cuts: dict) -> tuple | None:
    """Walk out from operator i until every wanted opener (or closer) is met: (where, None). pairs: what opens a pair on
    this walk. When the last one wanted is the edge of a text block with more words in it: (where, how to cut it here)."""
    for n, want in enumerate(wanted):
        start, inner = i, []
        while True:
            i += step
            op = ops[i][1] if 0 <= i < len(ops) else None
            if op in pairs:                          # a whole pair that draws nothing sits here
                inner.append(pairs[op])
            elif inner and op == inner[-1]:
                inner.pop()
            elif op == want and not inner:
                break
            elif op is None or _draws_or_marks(op) or op == want or op in pairs.values():
                cut = cuts.get(start if step < 0 else start + 1) if want in (b"BT", b"ET") and n == len(wanted) - 1 else None
                return None if cut is None else (start, cut)
    return i, None


def _text_cuts(ops: list, page: PageContent) -> dict[int, list]:
    """{operator: what to write just before it to end the text block there and start a new one in the same place}. The
    fonts and sizes last from one block to the next; only the place on the page does not (ISO 32000-2, 9.4.1), so it is
    written again: the same matrix, the steps since then added up, then a step to where the last letter ended. The steps
    are added in single precision, as PDFium does: one matrix for all of it moved an edge pixel by one shade. Left out
    where that step is not sure to be the same in every viewer, when the letters are used to clip, or when a mark opened
    in the block is open."""
    out: dict[int, list] = {}
    state, saved = _TextState(), []
    line = None                         # the matrix of the last Tm and the steps since, while in a text block
    step: float | None = 0.0            # how far the letters since then have moved; None when that is not known
    marks = 0
    clipped = False                     # letters used to clip were drawn in this block: they do it at its ET, not before
    waiting: list[int] = []             # cuts that need the place to be set before the next letter
    advance = _Advances(page)
    for i, (operands, op) in enumerate(ops):
        if line is not None and marks == 0 and not state.clips and not clipped:
            out[i] = [([], b"ET"), ([], b"BT")]
            if line[0] is not None:
                out[i].append((list(line[0]), b"Tm"))
            if line[1] or line[2]:
                out[i].append(([FloatObject(line[1]), FloatObject(line[2])], b"Td"))
            scale = state.size * state.wide if state.size is not None else 0.0
            if step and scale:
                out[i].append(([ArrayObject([FloatObject(-1000.0 * step / scale)])], b"TJ"))
            elif step != 0.0:
                waiting.append(i)
        try:
            if op == b"BT":
                line, step, marks, clipped = (None, 0.0, 0.0), 0.0, 0, False
            elif op == b"ET":
                line, waiting = None, []
            elif op == b"q":
                saved.append(replace(state))
            elif op == b"Q" and saved:
                state = saved.pop()
            elif op in (b"BDC", b"BMC"):
                marks += 1
            elif op == b"EMC":
                marks -= 1
            elif state.set(op, operands):
                pass
            elif line is not None and op in (b"Td", b"TD", b"Tm", b"T*", b"'", b'"'):
                if op == b"Tm":
                    a, b, c, d, e, f = (float(v) for v in operands)     # six numbers, or this page is left alone
                    line = (operands, 0.0, 0.0)
                else:
                    x, y = (float(operands[0]), float(operands[1])) if op in (b"Td", b"TD") else (0.0, -state.leading)
                    line = (line[0], _single(line[1] + _single(x)), _single(line[2] + _single(y)))
                    if op == b"TD":
                        state.leading = -y
                    elif op == b'"':
                        state.word, state.char = float(operands[0]), float(operands[1])
                step, waiting = 0.0, []
            if op in SHOW_OPS:
                clipped = clipped or state.clips
                for k in waiting:
                    out.pop(k, None)
                waiting = []
                far = advance.over(operands[-1], state)
                step = None if step is None or far is None else step + far
        except (TypeError, ValueError, IndexError, OverflowError, struct.error):    # wrong numbers: no cut on this page
            return {}
    return out


def _single(v: float) -> float:
    return struct.unpack("f", struct.pack("f", v))[0]


@dataclass
class _TextState:
    size: float | None = None
    wide: float = 1.0
    char: float = 0.0
    word: float = 0.0
    leading: float = 0.0
    clips: bool = False

    def set(self, op: bytes, operands: list) -> bool:
        if op == b"Tf":
            self.size = float(operands[1])
        elif op == b"gs":
            self.size = None                    # it may set a font too: not known until the next Tf
        elif op == b"Tz":
            self.wide = float(operands[0]) / 100.0
        elif op == b"Tc":
            self.char = float(operands[0])
        elif op == b"Tw":
            self.word = float(operands[0])
        elif op == b"TL":
            self.leading = float(operands[0])
        elif op == b"Tr":
            self.clips = float(operands[0]) >= 4
        else:
            return False
        return True


class _Advances:
    """How far each string moves the place where the next letter goes, from the widths the page reader used. The letters
    are followed in the order they are drawn; when the page and this list do not agree, nothing is known any more."""

    def __init__(self, page: PageContent):
        self.glyphs = [g for g in page.glyphs if g.op.stream == ()]
        self.next, self.lost = 0, False

    def over(self, shown, state: _TextState) -> float | None:
        total, sure = 0.0, state.size is not None
        for part in shown if isinstance(shown, ArrayObject) else [shown]:
            if not isinstance(part, (int, float, str, bytes)) or isinstance(part, NameObject):
                self.lost = True                    # not a number and not letters: viewers do not agree on it
                break
            if isinstance(part, (int, float)):
                total -= float(part) / 1000.0 * (state.size or 0.0) * state.wide
                continue
            data = _string_bytes(part)
            while data and not self.lost:
                g = self.glyphs[self.next] if self.next < len(self.glyphs) else None
                n = g.op.code_bytes if g is not None else 1
                if g is None or int.from_bytes(data[:n], "big") != g.code:
                    self.lost = True
                    break
                self.next, data = self.next + 1, data[n:]
                long = math.sqrt(g.matrix[0] * g.matrix[0] + g.matrix[1] * g.matrix[1])
                wide = g.advance / long * 1000.0 if long else 0.5
                sure = sure and abs(wide - round(wide)) < 1e-3          # some viewers round a width to a whole number
                space = state.word if n == 1 and g.code == 32 else 0.0
                total += (wide / 1000.0 * (state.size or 0.0) + state.char + space) * state.wide
        return total if sure and not self.lost else None


def _draws_or_marks(op: bytes) -> bool:
    return op in SHOW_OPS or op in MC_OPS or op in OTHER_DRAWS or (op in PAINT and op != b"n")


def _with_spaces(by_op: dict[int, list], plan: PagePlan, artifact: list[bool]) -> dict[int, int]:
    """plan.owners, and the spaces drawn between two letters of one formula: they belong to it too."""
    owners, last, spaces = dict(plan.owners), None, []
    for index in sorted(by_op):
        for g in by_op[index]:
            if g.i in plan.owners and not artifact[index]:
                if plan.owners[g.i] == last:
                    owners.update((k, last) for k in spaces)
                last, spaces = plan.owners[g.i], []
            elif g.ch is not None and not g.ch.strip() and not artifact[index] and g.i not in plan.after and g.i not in plan.before:
                spaces.append(g.i)
            else:
                last, spaces = None, []
    return owners


def _text_owners(glyphs: list, plan: PagePlan, owners: dict[int, int], state: dict, then_by_owner: dict) -> dict[int, tuple]:
    """Owner of each non-formula glyph: ("t", block, part). A host glyph closes its part, so the formula read
    after it can sit between this text and the text that follows it in the same block."""
    out: dict[int, tuple] = {}
    for g in glyphs:
        if g.i in owners:
            continue
        if g.i in plan.before:
            out[g.i] = ("n", plan.before[g.i])
            continue
        owner = ("t", state["block"], state["part"])
        out[g.i] = owner
        if g.i in plan.after:
            then_by_owner[owner] = then_by_owner.get(owner, ()) + tuple(plan.after[g.i])
            state["part"] += 1
    return out


def _split_show(operands, op: bytes, glyphs: list, owners: dict[int, int], text_owner: dict[int, tuple]) -> list[tuple]:
    """Split one text-show operator into (owner, operator) pieces where the owner changes."""
    who = _glyph_owners(glyphs, owners, text_owner)
    if len(set(who.values())) <= 1:
        owner = next(iter(who.values()))
        return [(owner, (operands, op))]
    if op == b"TJ":
        return _split_tj(operands[0], glyphs, who)
    string = operands[-1]
    pieces = _split_string(_string_bytes(string), [g for g in glyphs if g.op.item == 0], who)
    out = []
    for n, (owner, data) in enumerate(pieces):
        if n == 0:
            out.append((owner, (list(operands[:-1]) + [ByteStringObject(data)], op)))
        else:
            out.append((owner, ([ByteStringObject(data)], b"Tj")))
    return out


def _glyph_owners(glyphs: list, owners: dict[int, int], text_owner: dict[int, tuple]) -> dict[int, tuple]:
    """Owner of every glyph. A space between two glyphs of the same formula belongs to that formula."""
    base = {g.i: (("f", owners[g.i]) if g.i in owners else text_owner[g.i]) for g in glyphs}
    seq = [g for g in glyphs]
    for k, g in enumerate(seq):
        if g.i in owners or (g.ch is not None and g.ch.strip()):
            continue
        before = next((base[h.i] for h in reversed(seq[:k]) if h.ch is None or h.ch.strip()), None)
        after = next((base[h.i] for h in seq[k + 1:] if h.ch is None or h.ch.strip()), None)
        if before is not None and before == after and before[0] == "f":
            base[g.i] = before
    return base


def _split_string(data: bytes, glyphs: list, who: dict[int, tuple]) -> list[tuple[tuple, bytes]]:
    pieces: list[tuple[tuple, bytes]] = []
    glyphs = sorted(glyphs, key=lambda g: g.op.char)
    for g in glyphs:
        start = g.op.char * g.op.code_bytes
        chunk = data[start:start + g.op.code_bytes]
        if pieces and pieces[-1][0] == who[g.i]:
            pieces[-1] = (pieces[-1][0], pieces[-1][1] + chunk)
        else:
            pieces.append((who[g.i], chunk))
    used = sum(len(p[1]) for p in pieces)
    if used < len(data) and pieces:      # trailing bytes that made no glyph stay with the last piece
        pieces[-1] = (pieces[-1][0], pieces[-1][1] + data[used:])
    return pieces


def _split_tj(array, glyphs: list, who: dict[int, tuple]) -> list[tuple]:
    pieces: list[tuple[tuple, ArrayObject]] = []
    pending = ArrayObject()   # numbers before the first glyph
    for item, element in enumerate(array):
        if not isinstance(element, (bytes, str)) or isinstance(element, NameObject):
            (pieces[-1][1] if pieces else pending).append(element)
            continue
        mine = [g for g in glyphs if g.op.item == item]
        if not mine:
            (pieces[-1][1] if pieces else pending).append(element)
            continue
        for owner, data in _split_string(_string_bytes(element), mine, who):
            if pieces and pieces[-1][0] == owner:
                pieces[-1][1].append(ByteStringObject(data))
            else:
                arr = ArrayObject(list(pending) if not pieces else [])
                pending = ArrayObject()
                arr.append(ByteStringObject(data))
                pieces.append((owner, arr))
    return [(owner, ([arr], b"TJ")) for owner, arr in pieces]


# ------------------------------------------------------------------ writing into tags a page already has
# A page that already has tags keeps every one of them. Where the math shares a marked piece (BDC ... EMC with an
# MCID) with words, that piece is cut around the math: the words keep the old tag and MCID (or a copy of the tag
# with a new MCID), the math gets its own /Formula piece with a new MCID. Marked content and text blocks must nest
# properly (ISO 32000-2, 14.6), so a cut goes only where the piece was opened: between whole text blocks when it was
# opened outside BT ... ET, inside one block when it was opened there. A block that holds words and math is cut
# inside it, which moves the tag inside that block; only operators that draw nothing are left outside.

PATH_BUILD = (b"m", b"l", b"c", b"v", b"y", b"re", b"h")
PAINT = (b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"n")
CLIP = (b"W", b"W*")
OTHER_DRAWS = (b"Do", b"sh", b"INLINE IMAGE", b"BI")
WORDS = ("w",)


@dataclass(frozen=True)
class Segment:
    old: int        # MCID of the marked piece it was cut from
    mcid: int       # its MCID in the new content
    label: tuple    # WORDS, or ("f", formula)


class CannotSplit(Exception):
    """A marked piece whose shape is not proved safe to cut. .why is the plain reason for the report."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


@dataclass(frozen=True)
class MarkedPiece:
    start: int        # index of its BDC
    end: int          # index of its EMC (-1: never closed)
    mcid: int | None
    named: bool       # its properties sit in the page resources, not inline
    nested: bool      # another MCID piece sits inside it, or it sits inside one


@dataclass(frozen=True)
class MarkedPage:
    pieces: list                  # MarkedPiece, in content order
    piece_of: list                # op index -> index into pieces of the MCID piece around it, or -1
    match: dict                   # BDC/BMC index -> its EMC index
    q_depth: list                 # op index -> graphics-state depth before it
    bt_depth: list                # op index -> 1 inside BT ... ET, else 0
    mcids: set                    # every MCID the page's own content uses
    repeated: frozenset = frozenset()   # MCIDs that more than one piece uses


def scan_marked(ops: list, named_mcids: dict | None = None) -> MarkedPage:
    """named_mcids: {property list name in the page resources: the MCID it holds}, for pieces like /Span /MC1 BDC."""
    named_mcids = named_mcids or {}
    match: dict[int, int] = {}
    stack: list[int] = []
    q_depth, q, bt_depth, bt = [], 0, [], 0
    for i, (operands, op) in enumerate(ops):
        q_depth.append(q)
        bt_depth.append(bt)
        if op == b"BT":
            bt = 1
        elif op == b"ET":
            bt = 0
        elif op == b"q":
            q += 1
        elif op == b"Q":
            q -= 1
        elif op in (b"BDC", b"BMC"):
            stack.append(i)
        elif op == b"EMC" and stack:
            match[stack.pop()] = i
    pieces, mcids, repeated = [], set(), set()
    for i, (operands, op) in enumerate(ops):
        if op != b"BDC" or len(operands) < 2:
            continue
        props = operands[1]
        if isinstance(props, DictionaryObject):
            if "/MCID" not in props:
                continue
            mcid = _whole(props["/MCID"])
            if mcid is None:
                raise CannotSplit("tags_do_not_match")
            repeated.update({mcid} & mcids)
            mcids.add(mcid)
            pieces.append(MarkedPiece(i, match.get(i, -1), mcid, False, False))
        elif isinstance(props, NameObject) and str(operands[0]) not in ("/OC", "/Artifact"):
            mcid = named_mcids.get(str(props))       # an MCID kept in the resources counts like any other
            if mcid is not None:
                repeated.update({mcid} & mcids)
                mcids.add(mcid)
            pieces.append(MarkedPiece(i, match.get(i, -1), mcid, True, False))
    pieces = [p for p in pieces if p.mcid is not None or not _inside_any(p, pieces)]   # a named group inside a
    piece_of = [-1] * len(ops)                                                          # tagged piece is kept whole
    nested = set()
    for n, p in enumerate(pieces):
        end = p.end if p.end >= 0 else len(ops) - 1
        for i in range(p.start, end + 1):
            if piece_of[i] != -1:
                nested.update((n, piece_of[i]))
            piece_of[i] = n
    pieces = [MarkedPiece(p.start, p.end, p.mcid, p.named, n in nested) for n, p in enumerate(pieces)]
    return MarkedPage(pieces, piece_of, match, q_depth, bt_depth, mcids, frozenset(repeated))


def _whole(value) -> int | None:
    """A whole number from the file, or None for anything else (a name, a string, 1.5)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value) if float(value) == int(value) else None


def _inside_any(p: MarkedPiece, pieces: list) -> bool:
    return any(o.mcid is not None and o.start < p.start and (o.end < 0 or p.start < o.end) for o in pieces)


def split_marked(ops: list, page: PageContent, marked: MarkedPage, owners: dict[int, int],
                 bars: dict[int, tuple[int, int]], next_mcid: int,
                 view_box: tuple | None = None) -> tuple[list, dict[int, list[Segment]], dict[int, str]]:
    """Cut the marked pieces that hold math. owners: glyph -> formula; bars: path start -> (paint op, formula).
    Returns (new operators, {old MCID: its segments in content order}, {formula: why it could not be cut}).
    A formula that failed leaves its pieces as they were; the caller drops it and calls again."""
    by_op: dict[int, list] = {}
    for g in page.glyphs:
        if g.op.stream == ():
            by_op.setdefault(g.op.index, []).append(g)
    touched: dict[int, set[int]] = {}
    for g in page.glyphs:
        if g.i in owners and g.op.stream == ():
            touched.setdefault(marked.piece_of[g.op.index], set()).add(owners[g.i])
    with_text = {marked.piece_of[g.op.index] for g in page.glyphs if g.op.stream == ()}
    for start, (paint, f) in bars.items():        # a bar in a piece of its own (no text) belongs with its formula
        n = marked.piece_of[paint]
        if n != -1 and marked.piece_of[start] == n and n not in with_text:
            touched.setdefault(n, set()).add(f)
    owners = _bridge_spaces(page, marked, owners)
    edge = _on_pixel_edge(page.glyphs, view_box or page.mediabox)
    bar_label = {}
    for start, (paint, f) in bars.items():
        n = marked.piece_of[paint]
        if n != -1 and marked.piece_of[start] == n and f in touched.get(n, ()):
            bar_label[paint] = ("f", f)      # a bar drawn in another piece is left where it is
    failed: dict[int, str] = {}
    if -1 in touched:
        for f in touched.pop(-1):
            failed[f] = "math_outside_every_tag"
    plans: dict[int, list] = {}
    for n, formulas in touched.items():
        piece = marked.pieces[n]
        try:
            if piece.named:
                raise CannotSplit("tag_details_kept_elsewhere")
            if piece.nested or piece.end < 0:
                raise CannotSplit("tags_not_nested_properly")
            if piece.mcid in marked.repeated:
                raise CannotSplit("tag_number_used_twice")
            cuts: list = []
            plans[n] = _cut_piece(ops, piece, marked, by_op, owners, bar_label, cuts)
            if any(_moves_an_edge_glyph(ops, by_op, op_index, moved, edge) for op_index, moved in cuts):
                raise CannotSplit("cut_on_a_pixel_edge")
        except CannotSplit as e:
            for f in formulas:
                failed.setdefault(f, e.why)
    for n, (_, labels) in plans.items():
        for f, why in _not_together(labels).items():
            failed.setdefault(f, why)
    if failed:
        return ops, {}, failed
    return _apply_cuts(ops, marked, plans, next_mcid), _segments(marked, plans, next_mcid), {}


def _bridge_spaces(page: PageContent, marked: MarkedPage, owners: dict[int, int]) -> dict[int, int]:
    """A space drawn on its own between two glyphs of the same formula joins that formula (the same rule
    _glyph_owners applies inside one text command). Content order, across marked pieces: the math in "3/100 = 3%" can
    sit in two pieces with the space before "=" opening the second one. A space outside every tag is left alone."""
    glyphs = sorted((g for g in page.glyphs if g.op.stream == () and g.ch is not None),
                    key=lambda g: (g.op.index, g.op.item, g.op.char))
    out = dict(owners)
    inked = [k for k, g in enumerate(glyphs) if g.ch.strip()]
    for a, b in zip(inked, inked[1:]):
        fa, fb = owners.get(glyphs[a].i), owners.get(glyphs[b].i)
        if fa is None or fa != fb:
            continue
        for g in glyphs[a + 1:b]:
            if g.i not in owners and marked.piece_of[g.op.index] != -1:
                out[g.i] = fa
    return out


def _not_together(labels: list) -> dict[int, str]:
    """A formula's segments must follow each other inside one piece, with no words between them."""
    out = {}
    seen, last = set(), None
    for label in labels:
        if label != last and label in seen and label[0] == "f":
            out[label[1]] = "words_inside_the_math"
        seen.add(label)
        last = label
    return out


def _segments(marked: MarkedPage, plans: dict, next_mcid: int) -> dict[int, list[Segment]]:
    out: dict[int, list[Segment]] = {}
    counter = [next_mcid]
    for n in sorted(plans):
        out[marked.pieces[n].mcid] = _assign(marked.pieces[n].mcid, plans[n][1], counter)
    return out


def _assign(old: int, labels: list, counter: list) -> list[Segment]:
    """The old MCID stays with the first words segment (or the only segment); the others get new MCIDs."""
    keep = next((k for k, lb in enumerate(labels) if lb == WORDS), 0)
    out = []
    for k, label in enumerate(labels):
        if k == keep:
            out.append(Segment(old, old, label))
        else:
            out.append(Segment(old, counter[0], label))
            counter[0] += 1
    return out


def _apply_cuts(ops: list, marked: MarkedPage, plans: dict, next_mcid: int) -> list:
    out: list = []
    counter = [next_mcid]
    pos = 0
    for n in sorted(plans):
        piece = marked.pieces[n]
        emitted, labels = plans[n]
        segs = _assign(piece.mcid, labels, counter)
        out.extend(ops[pos:piece.start])
        if len(labels) == 1:                   # the piece holds only this math: nothing to cut
            out.extend(ops[piece.start:piece.end + 1])
        else:
            tag, props = ops[piece.start][0][0], ops[piece.start][0][1]
            for item in emitted:
                if item[0] == "op":
                    out.append(item[1])
                elif item[0] == "close":
                    out.append(([], b"EMC"))
                else:
                    seg = segs[item[1]]
                    if seg.label == WORDS:
                        new = DictionaryObject({k: v for k, v in props.items()})
                        new[NameObject("/MCID")] = NumberObject(seg.mcid)
                        out.append(([tag, new], b"BDC"))
                    else:
                        out.append(([NameObject("/Formula"), DictionaryObject(
                            {NameObject("/MCID"): NumberObject(seg.mcid)})], b"BDC"))
        pos = piece.end + 1
    out.extend(ops[pos:])
    return out


# ---- one marked piece: tokens, labels, then where the cuts go

def _cut_piece(ops, piece: MarkedPiece, marked: MarkedPage, by_op, owners, bar_label,
               cuts: list | None = None) -> tuple[list, list]:
    props = ops[piece.start][0][1]
    if "/ActualText" in props or "/Alt" in props or "/E" in props:
        raise CannotSplit("tag_has_its_own_words")
    in_text = marked.bt_depth[piece.start] == 1
    if marked.bt_depth[piece.end] != marked.bt_depth[piece.start]:
        raise CannotSplit("text_block_crosses_the_tag")
    tokens = _tokens(ops, piece.start + 1, piece.end, marked, by_op, owners, bar_label, in_block=in_text,
                     cuts=[] if cuts is None else cuts)
    if not any(t[0] != "glue" for t in tokens):
        raise CannotSplit("nothing_drawn_in_the_tag")
    _fill_neutral(tokens)
    _check_no_drawing_in_math(tokens)
    emitted, labels = _emit(ops, tokens)
    if len(labels) > 1:
        _check_nesting(emitted)
    return emitted, labels


def _tokens(ops, lo, hi, marked, by_op, owners, bar_label, in_block: bool, cuts: list | None = None) -> list:
    """("glue", i) draws nothing; ("atom", label|None, [op]) draws; ("group", label|None, [tokens], i, j) is a
    marked piece inside (kept whole); ("block", label|"mixed"|None, [tokens], i, j) is BT ... ET.
    Every text command cut in two is added to cuts as (operator index, glyph ids of the later pieces)."""
    cuts = [] if cuts is None else cuts
    out = []
    i = lo
    while i < hi:
        operands, op = ops[i]
        if op == b"BT":
            if in_block:
                raise CannotSplit("text_block_inside_text_block")
            j = next((k for k in range(i + 1, hi) if ops[k][1] in (b"ET", b"BT")), None)
            if j is None or ops[j][1] != b"ET":
                raise CannotSplit("text_block_crosses_the_tag")
            inner = _tokens(ops, i + 1, j, marked, by_op, owners, bar_label, in_block=True, cuts=cuts)
            out.append(("block", _label_of(inner, allow_mixed=True), inner, i, j))
            i = j + 1
        elif op == b"ET":
            raise CannotSplit("text_block_crosses_the_tag")
        elif op in (b"BDC", b"BMC"):
            j = marked.match.get(i)
            if j is None or j >= hi:
                raise CannotSplit("tags_not_nested_properly")
            if op == b"BDC" and len(operands) > 1 and isinstance(operands[1], DictionaryObject) \
                    and "/MCID" in operands[1]:
                raise CannotSplit("tags_not_nested_properly")
            inner = _tokens(ops, i + 1, j, marked, by_op, owners, bar_label, in_block, cuts=cuts)
            label = _label_of(inner, allow_mixed=False)
            out.append(("group", label, inner, i, j))
            i = j + 1
        elif op == b"EMC":
            raise CannotSplit("tags_not_nested_properly")
        elif op in PATH_BUILD or op in CLIP:
            j = i
            while j < hi and (ops[j][1] in PATH_BUILD or ops[j][1] in CLIP):
                j += 1
            if j >= hi or ops[j][1] not in PAINT:
                raise CannotSplit("drawing_cut_in_half")
            if ops[j][1] == b"n":                  # a clip or an unpainted path draws nothing
                out.extend(("glue", ops[k]) for k in range(i, j + 1))
            else:
                out.append(("atom", bar_label.get(j), [ops[k] for k in range(i, j + 1)]))
            i = j + 1
        elif op in PAINT:
            out.append(("glue", ops[i]) if op == b"n" else ("atom", bar_label.get(i), [ops[i]]))
            i += 1
        elif op in SHOW_OPS and i in by_op:
            text_owner = {g.i: WORDS for g in by_op[i] if g.i not in owners}
            pieces = _split_show(operands, op, by_op[i], owners, text_owner)
            if len(pieces) > 1 and not in_block:
                raise CannotSplit("text_outside_a_text_block")
            if len(pieces) > 1:
                cuts.append((i, _after_first_cut(by_op[i], owners, text_owner)))
            for owner, piece in pieces:
                out.append(("atom", owner, [piece]))
            i += 1
        elif op in OTHER_DRAWS:
            out.append(("atom", None, [ops[i]]))
            i += 1
        else:
            out.append(("glue", ops[i]))
            i += 1
    return out


# A cut inside one text command makes the viewer add up glyph positions in two runs instead of one. The sums can
# differ in the last float digits, so a glyph that starts exactly on a snap point may land one step over. That can
# hit the rest of the command and every later command on the same text line, in any tag. A cut is refused when one
# of those glyphs sits on a snap point at the 150 dpi the pictures are checked at. Measured with PDFium at 150 dpi:
# the standard fonts snap at thirds of a pixel, an embedded font flipped at a whole pixel; 70 cuts with glyphs on
# half pixels changed nothing. Other zoom levels and other viewers were not checked.
LINE_ENDS = (b"Td", b"TD", b"Tm", b"T*", b"'", b'"', b"BT", b"ET")
CHECK_DPI = 150
SNAPS_PER_PX = 3
EDGE_PX = 0.003


def _on_pixel_edge(glyphs: list, box: tuple) -> frozenset:
    """Glyphs whose start, along the way the text runs, sits within EDGE_PX of a snap point at CHECK_DPI."""
    x0, y1 = box[0], box[3]
    out = set()
    for g in glyphs:
        coords = []
        if abs(g.matrix[0]) > 1e-9:
            coords.append((g.origin[0] - x0) * CHECK_DPI / 72)
        if abs(g.matrix[1]) > 1e-9:
            coords.append((y1 - g.origin[1]) * CHECK_DPI / 72)
        if any(abs(v * SNAPS_PER_PX - round(v * SNAPS_PER_PX)) < EDGE_PX * SNAPS_PER_PX for v in coords):
            out.add(g.i)
    return frozenset(out)


def _after_first_cut(glyphs: list, owners, text_owner) -> list[int]:
    who = _glyph_owners(glyphs, owners, text_owner)
    order = sorted(glyphs, key=lambda g: (g.op.item, g.op.char))
    first = next(k for k, g in enumerate(order) if who[g.i] != who[order[0].i])
    return [g.i for g in order[first:]]


def _moves_an_edge_glyph(ops: list, by_op: dict, op_index: int, moved: list[int], edge: frozenset) -> bool:
    if any(i in edge for i in moved):
        return True
    for k in range(op_index + 1, len(ops)):
        if ops[k][1] in LINE_ENDS:
            return False
        if any(g.i in edge for g in by_op.get(k, ())):
            return True
    return False


def _label_of(tokens: list, allow_mixed: bool):
    labels = {t[1] for t in tokens if t[0] != "glue" and t[1] is not None}
    if "mixed" in labels:
        raise CannotSplit("marked_piece_inside_is_cut")
    if len(labels) <= 1:
        return next(iter(labels), None)
    if allow_mixed:
        return "mixed"
    raise CannotSplit("marked_piece_inside_is_cut")


def _fill_neutral(tokens: list) -> None:
    """Something that draws but is no glyph of anything (an underline, a picture) goes with what comes before it,
    or with what comes after it at the start."""
    def flat(ts):
        for t in ts:
            if t[0] == "block" and t[1] == "mixed":
                yield from flat(t[2])
            elif t[0] != "glue":
                yield t
    labelled = [t for t in flat(tokens)]
    first = next((t[1] for t in labelled if t[1] is not None), None)
    _fill(tokens, [first])


def _fill(tokens: list, last: list) -> None:
    for k, t in enumerate(tokens):
        if t[0] == "glue":
            continue
        if t[0] == "block" and t[1] == "mixed":
            _fill(t[2], last)
            continue
        if t[1] is None:
            tokens[k] = (t[0], last[0]) + tuple(t[2:])
        else:
            last[0] = t[1]


def _check_no_drawing_in_math(tokens: list) -> None:
    for t in tokens:
        if t[0] == "block" and t[1] == "mixed":
            _check_no_drawing_in_math(t[2])
        elif t[0] != "glue" and t[1] not in (None, WORDS) and _draws_more(t):
            raise CannotSplit("drawing_next_to_the_math")


def _draws_more(token) -> bool:
    """A picture, a shading or a drawn group (which may hold words of its own): never hidden behind the math's Alt."""
    if token[0] == "atom":
        return any(op[1] in OTHER_DRAWS for op in token[2])
    if token[0] in ("group", "block"):
        return any(_draws_more(t) for t in token[2])
    return False


def _flat_ops(ops: list, token) -> list:
    if token[0] == "glue":
        return [token[1]]
    if token[0] == "atom":
        return list(token[2])
    return [ops[token[3]]] + [op for t in token[2] for op in _flat_ops(ops, t)] + [ops[token[4]]]


def _emit(ops: list, tokens: list) -> tuple[list, list]:
    """Items: ("op", operator) | ("open", segment number) | ("close",). Labels: one per segment, in order."""
    out: list = []
    labels: list = []
    state = {"open": None}

    def open_(label):
        labels.append(label)
        out.append(("open", len(labels) - 1))
        state["open"] = label

    def close():
        if state["open"] is not None:
            out.append(("close",))
            state["open"] = None

    def put(operators):
        out.extend(("op", op) for op in operators)

    glue: list = []
    for t in tokens:
        if t[0] == "glue":
            glue.append(t[1])
            continue
        label = t[1]
        if t[0] == "block" and label == "mixed":
            _cut_in_glue(out, glue, close)
            glue = []
            put([ops[t[3]]])                       # BT
            inner_glue: list = []
            for inner in t[2]:
                if inner[0] == "glue":
                    inner_glue.append(inner[1])
                    continue
                if state["open"] != inner[1]:
                    close()
                    put(inner_glue)
                    inner_glue = []
                    open_(inner[1])
                put(inner_glue)
                inner_glue = []
                put(_flat_ops(ops, inner))
            put(inner_glue)
            close()
            put([ops[t[4]]])                       # ET
            continue
        if state["open"] == label:
            put(glue)
        elif state["open"] is None and not out:    # the first thing drawn: the tag stays where it was opened
            open_(label)
            put(glue)
        else:
            _cut_in_glue(out, glue, lambda: (close(), open_(label)))
        glue = []
        put(_flat_ops(ops, t))
    put(glue)
    close()
    return out, labels


def _cut_in_glue(out: list, glue: list, cut_here) -> None:
    """Cut inside a run of operators that draw nothing, right after the last q ... Q that began before the run
    ends, so no piece is left holding half of a q ... Q pair."""
    depth, cut = 0, 0
    for k, (operands, op) in enumerate(glue):
        if op == b"q":
            depth += 1
        elif op == b"Q":
            depth -= 1
            if depth <= 0:
                cut = k + 1
                depth = 0
    out.extend(("op", op) for op in glue[:cut])
    cut_here()
    out.extend(("op", op) for op in glue[cut:])


def _check_nesting(emitted: list) -> None:
    """Every new piece must open and close at the same text-block and q ... Q depth and never reach outside it."""
    bt = q = inner = 0
    open_at = None
    for item in emitted:
        if item[0] == "close":
            if open_at != (bt, q, inner):
                raise CannotSplit("drawing_state_crosses_the_cut")
            open_at = None
            continue
        if item[0] == "open":
            if open_at is not None:
                raise CannotSplit("drawing_state_crosses_the_cut")
            open_at = (bt, q, inner)
            continue
        op = item[1][1]
        if op == b"BT":
            bt += 1
        elif op == b"ET":
            bt -= 1
        elif op == b"q":
            q += 1
        elif op == b"Q":
            q -= 1
        elif op in (b"BDC", b"BMC"):
            inner += 1
        elif op == b"EMC":
            inner -= 1
        if open_at is not None and (bt < open_at[0] or q < open_at[1] or inner < open_at[2]):
            raise CannotSplit("drawing_state_crosses_the_cut")
    if open_at is not None or bt != 0 or inner != 0:
        raise CannotSplit("drawing_state_crosses_the_cut")
