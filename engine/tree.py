"""Expression tree helpers (node shapes are fixed by docs/CONTRACTS.md)."""
from __future__ import annotations

BLANK = "blank"        # a text leaf with this value is a place to write an answer: "____" or an empty box
# Units printed short: what one is called, what more are called. "12 mm" and "12 millimeters" mean the same.
UNIT_WORDS = {"m": ("meter", "meters"),      # only where engine/units.py proves it: "6 m x 3 m"
              "cm": ("centimeter", "centimeters"), "mm": ("millimeter", "millimeters"),
              "km": ("kilometer", "kilometers"), "kg": ("kilogram", "kilograms"), "mg": ("milligram", "milligrams"),
              "ml": ("milliliter", "milliliters"), "ft": ("foot", "feet"), "yd": ("yard", "yards"),
              "mi": ("mile", "miles"), "lb": ("pound", "pounds"), "oz": ("ounce", "ounces"), "hr": ("hour", "hours")}
UNIT_BY_WORD = {w: unit for unit, pair in UNIT_WORDS.items() for w in pair}
LEAF_TYPES = ("num", "id", "op", "text")

OP_CANON = {"-": "\u2212", "\u2013": "\u2212", "*": "\u00d7", "\u00b7": "\u00d7", "\u22c5": "\u00d7", "\u2022": "\u00d7", "/": "\u00f7"}


def leaf(t: str, v: str, glyph_ids: list[int]) -> dict:
    return {"t": t, "v": v, "g": list(glyph_ids)}


def row(children: list[dict]) -> dict:
    if len(children) == 1:
        return children[0]
    return {"t": "row", "c": list(children)}


def lines_row(trees: list[dict]) -> dict:
    """One row from the trees of the printed lines of one working. "lines" says which item starts each line."""
    if len(trees) == 1:
        return trees[0]
    items, starts = [], []
    for t in trees:
        starts.append(len(items))
        items += t["c"] if t["t"] == "row" else [t]
    return {"t": "row", "c": items, "lines": starts}


def printed_lines(tree: dict) -> list[dict]:
    """The tree of each printed line (just the tree itself when everything is on one line)."""
    starts = tree.get("lines")
    if not starts:
        return [tree]
    return [row(tree["c"][a:b]) for a, b in zip(starts, starts[1:] + [len(tree["c"])])]


def children(node: dict) -> list[dict]:
    t = node["t"]
    if t == "row":
        return list(node["c"])
    if t == "frac":
        return [node["n"], node["d"]]
    if t == "sup":
        return [node["b"], node["e"]]
    if t == "sub":
        return [node["b"], node["s"]]
    if t == "root":
        return [node["c"]] + ([node["i"]] if node.get("i") else [])
    if t == "mixed":
        return [node["w"], node["f"]]
    return []


def glyph_ids(node: dict) -> list[int]:
    """Every glyph index the tree uses, with repeats (so the checker can catch double use)."""
    out = list(node.get("g", [])) if node["t"] in LEAF_TYPES or node["t"] in ("root", "frac", "sup") else []
    for child in children(node):
        out.extend(glyph_ids(child))
    return out


def canonical(node: dict):
    """Structure only: no glyph ids or boxes; numbers by value; ops by meaning. Used to compare trees."""
    t = node["t"]
    if t == "num":
        v = node["v"].replace(",", "")
        return ("num", v)
    if t == "id":
        return ("id", node["v"].lower())
    if t == "op":
        return ("op", OP_CANON.get(node["v"], node["v"]))
    if t == "text":
        return ("text", "/".join(UNIT_BY_WORD.get(w, w) for w in node["v"].lower().split("/")))
    if t == "row":
        flat = []
        for child in node["c"]:
            c = canonical(child)
            if c[0] == "row":
                flat.extend(c[1])
            else:
                flat.append(c)
        for k in range(1, len(flat)):         # "5 dollars" and "$5" mean the same
            if flat[k] == ("op", "$") and flat[k - 1][0] in ("num", "mixed") and flat[k - 2:k - 1] != [("op", "$")]:
                flat[k - 1:k + 1] = [flat[k], flat[k - 1]]
        return flat[0] if len(flat) == 1 else ("row", tuple(flat))
    if t == "root":
        return ("root", canonical(node["c"]), canonical(node["i"]) if node.get("i") else None)
    if t == "sup":
        return ("sup", _strip_parens(canonical(node["b"])), canonical(node["e"]))
    return (t,) + tuple(canonical(c) for c in children(node))


def _strip_parens(c):
    """(a + b) squared and a + b with the base drawn in parentheses mean the same: compare without them."""
    if c[0] == "row" and len(c[1]) >= 3 and c[1][0] == ("op", "(") and c[1][-1] == ("op", ")"):
        inner = c[1][1:-1]
        return inner[0] if len(inner) == 1 else ("row", inner)
    return c


def is_simple(node: dict) -> bool:
    """A single number or letter: can be spoken without begin/end markers."""
    return node["t"] in ("num", "id")
