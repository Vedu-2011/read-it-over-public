"""Tree -> Presentation MathML (the <math> string in each Reading)."""
from __future__ import annotations

from xml.sax.saxutils import escape

from .tree import OP_CANON

INVISIBLE_PLUS = "&#x2064;"   # between the whole number and the fraction of a mixed number


def to_mathml(node: dict) -> str:
    return f'<math xmlns="http://www.w3.org/1998/Math/MathML">{_ml(node)}</math>'


def _ml(node: dict) -> str:
    t = node["t"]
    if t == "num":
        return f"<mn>{escape(node['v'])}</mn>"
    if t == "id":
        return f"<mi>{escape(node['v'])}</mi>"
    if t == "op":
        return f"<mo>{escape(OP_CANON.get(node['v'], node['v']))}</mo>"
    if t == "text":
        return f"<mtext>{escape(node['v'])}</mtext>"
    if t == "row":
        return "<mrow>" + "".join(_ml(c) for c in node["c"]) + "</mrow>"
    if t == "frac":
        return f"<mfrac>{_ml(node['n'])}{_ml(node['d'])}</mfrac>"
    if t == "mixed":
        return f"<mrow>{_ml(node['w'])}<mo>{INVISIBLE_PLUS}</mo>{_ml(node['f'])}</mrow>"
    if t == "sup":
        return f"<msup>{_ml(node['b'])}{_ml(node['e'])}</msup>"
    if t == "sub":
        return f"<msub>{_ml(node['b'])}{_ml(node['s'])}</msub>"
    if t == "root":
        if node.get("i"):
            return f"<mroot>{_ml(node['c'])}{_ml(node['i'])}</mroot>"
        return f"<msqrt>{_ml(node['c'])}</msqrt>"
    raise ValueError(f"unknown node type {t!r}")
