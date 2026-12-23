"""Rewrite one page's content stream so every piece of text sits in a marked-content sequence with an MCID.

Nothing that draws is changed: the only new operators are BDC/EMC, and a text-show operator is split in two only
where a formula starts or ends inside it (consecutive Tj/TJ operators draw exactly what one would).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from pypdf.generic import ArrayObject, ByteStringObject, DictionaryObject, FloatObject, NameObject, NumberObject

from .glyphs import PageContent, _string_bytes

SHOW_OPS = (b"Tj", b"TJ", b"'", b'"')
MC_OPS = (b"BDC", b"BMC", b"EMC")


@dataclass
class Unit:
    """One marked-content sequence we added: its MCID and who owns it."""
    mcid: int
    owner: tuple          # ("f", formula) | ("t", text_block, part) | ("x", op_index) for a form XObject
    block: int            # BT...ET block number (-1 outside text)
    then: tuple = ()      # formulas read right after this unit (their host glyph ends it)


@dataclass
class PagePlan:
    owners: dict[int, int]                         # page glyph index -> formula index
    bars: dict[int, tuple[int, int]]               # path start op index -> (paint op index, formula index)
    form_names_with_text: set[str] = field(default_factory=set)
    after: dict[int, list[int]] = field(default_factory=dict)  # host glyph index -> formulas read right after it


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
        out.append(([NameObject(tag), DictionaryObject({NameObject("/MCID"): NumberObject(mcid)})], b"BDC"))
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
            text_owner = _text_owners(by_op[index], plan, state, then_by_owner)
            for owner, piece in _split_show(operands, op, by_op[index], plan.owners, text_owner):
                open_(owner)
                out.append(piece)
                if owner in then_by_owner:     # this piece holds a host glyph: its formulas are read after it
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
    return exact_numbers(out), units


def _text_owners(glyphs: list, plan: PagePlan, state: dict, then_by_owner: dict) -> dict[int, tuple]:
    """Owner of each non-formula glyph: ("t", block, part). A host glyph closes its part, so the formula read
    after it can sit between this text and the text that follows it in the same block."""
    out: dict[int, tuple] = {}
    for g in glyphs:
        if g.i in plan.owners:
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
