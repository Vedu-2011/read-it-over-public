"""Dev only (fh4 job 040, step 6): read a saved file's tag tree from the top and compare two files.

Written apart from the fixer: it uses pikepdf (qpdf), not pypdf, and none of engine/marking.py or engine/structure.py.

    .venv/bin/python -m engine.dev.tag_walk before.pdf after.pdf

walk(path) reads, for every page, what each marked piece (MCID) draws in content order (the bytes of every text
string, plus a token for every picture, form and painted path), then walks the structure tree from StructTreeRoot
down and lists every tag and every piece it points to, in reading order.

compare(before, after) lists every way the after file breaks the rules of job 040:
- the text and drawings reached through the tags, in tag order, must be the same bytes in the same order
- every piece the page content marks must be reached exactly once (unless it was unreached before too)
- the ParentTree must point every piece back to the tag that holds it
- every tag the file had keeps its kind, Alt, ActualText and order; the only new tags are Formula tags with an Alt
- what is drawn outside every tag (decoration, untagged text) stays the same
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass, field

import pikepdf

SHOW = {"Tj", "TJ", "'", '"'}
PAINT = {"S", "s", "f", "F", "f*", "B", "B*", "b", "b*"}


@dataclass
class Walk:
    pieces: dict = field(default_factory=dict)      # (page, mcid) -> bytes drawn inside it
    outside: dict = field(default_factory=dict)     # page -> bytes drawn outside every MCID piece
    content_mcids: dict = field(default_factory=dict)  # page -> [mcid] in content order
    tags: list = field(default_factory=list)        # [(depth, S, Alt, ActualText, ref)] in tree order
    refs: list = field(default_factory=list)        # [(page, mcid, tag number)] in tree order
    parent_tree: dict = field(default_factory=dict)  # (page, mcid) -> tag number the ParentTree names, or None
    problems: list = field(default_factory=list)


def _text(obj) -> bytes:
    if isinstance(obj, pikepdf.String):
        return bytes(obj)
    if isinstance(obj, pikepdf.Array):
        return b"".join(bytes(x) for x in obj if isinstance(x, pikepdf.String))
    return b""


def _read_content(page, n: int, walk: Walk) -> None:
    stack: list = []
    out = walk.outside.setdefault(n, [])
    order = walk.content_mcids.setdefault(n, [])
    props_res = page.obj.get("/Resources", {}).get("/Properties", {}) if "/Resources" in page.obj else {}
    for operands, op in pikepdf.parse_content_stream(page):
        op = str(op)
        if op in ("BDC", "BMC"):
            mcid = None
            if op == "BDC" and len(operands) > 1:
                props = operands[1]
                if isinstance(props, pikepdf.Name) and props in props_res:
                    props = props_res[props]
                if isinstance(props, pikepdf.Dictionary) and "/MCID" in props:
                    mcid = int(props["/MCID"])
            if mcid is not None:
                if any(m is not None for m in stack):
                    walk.problems.append(f"page {n}: MCID {mcid} opened inside another MCID")
                if (n, mcid) in walk.pieces:
                    walk.problems.append(f"page {n}: MCID {mcid} used twice in the content")
                walk.pieces.setdefault((n, mcid), [])
                order.append(mcid)
            stack.append(mcid)
            continue
        if op == "EMC":
            if not stack:
                walk.problems.append(f"page {n}: EMC with nothing open")
            else:
                stack.pop()
            continue
        if op in SHOW:
            token = _text(operands[-1])
        elif op == "Do":
            token = b"\x00Do" + bytes(str(operands[0]), "latin-1") + b"\x00"
        elif op == "INLINE IMAGE":
            token = b"\x00BI\x00"
        elif op == "sh":
            token = b"\x00sh\x00"
        elif op in PAINT:
            token = b"\x00" + op.encode() + b"\x00"
        else:
            continue
        mcid = next((m for m in reversed(stack) if m is not None), None)
        (walk.pieces[(n, mcid)] if mcid is not None else out).append(token)
    if stack:
        walk.problems.append(f"page {n}: {len(stack)} marked pieces never closed")
    for key in [k for k in walk.pieces if k[0] == n]:
        walk.pieces[key] = b"".join(walk.pieces[key])
    walk.outside[n] = b"".join(out)


def _kids(k) -> list:
    if k is None:
        return []
    if isinstance(k, pikepdf.Array):
        return list(k)
    return [k]


def _str(obj) -> str | None:
    return str(obj) if obj is not None else None


def _walk_tree(pdf: pikepdf.Pdf, walk: Walk) -> dict:
    page_no = {p.obj.objgen: i + 1 for i, p in enumerate(pdf.pages)}
    root = pdf.Root.get("/StructTreeRoot")
    if root is None:
        return {}
    tag_of: dict = {}                 # element objgen -> tag number
    seen: set = set()

    def visit(elem, depth: int, pg):
        key = elem.objgen if elem.is_indirect else ("direct", id(elem))
        if key in seen:
            walk.problems.append(f"tag {_str(elem.get('/S'))} reached twice (a loop or a shared tag)")
            return
        seen.add(key)
        number = len(walk.tags)
        tag_of[key] = number
        walk.tags.append((depth, _str(elem.get("/S")), _str(elem.get("/Alt")), _str(elem.get("/ActualText"))))
        pg = elem.get("/Pg", pg)
        for kid in _kids(elem.get("/K")):
            if isinstance(kid, int) and not isinstance(kid, bool):
                walk.refs.append((page_no.get(pg.objgen) if pg is not None else None, int(kid), number))
            elif isinstance(kid, pikepdf.Dictionary):
                kind = kid.get("/Type")
                if kind == "/MCR":
                    if "/Stm" in kid:
                        walk.refs.append(("stm", int(kid["/MCID"]), number))
                        continue
                    kpg = kid.get("/Pg", pg)
                    walk.refs.append((page_no.get(kpg.objgen) if kpg is not None else None, int(kid["/MCID"]), number))
                elif kind == "/OBJR":
                    walk.refs.append(("objr", None, number))
                else:
                    visit(kid, depth + 1, pg)

    for top in _kids(root.get("/K")):
        if isinstance(top, pikepdf.Dictionary):
            visit(top, 0, None)
    return tag_of


def _number_tree(node, out: dict, depth: int = 0) -> None:
    if node is None or depth > 32:
        return
    nums = node.get("/Nums")
    if nums is not None:
        for i in range(0, len(nums) - 1, 2):
            out[int(nums[i])] = nums[i + 1]
    for kid in node.get("/Kids", []) or []:
        _number_tree(kid, out, depth + 1)


def _read_parent_tree(pdf: pikepdf.Pdf, walk: Walk, tag_of: dict) -> None:
    root = pdf.Root.get("/StructTreeRoot")
    if root is None:
        return
    keys: dict = {}
    _number_tree(root.get("/ParentTree"), keys)
    for n, page in enumerate(pdf.pages, start=1):
        key = page.obj.get("/StructParents")
        if key is None:
            continue
        arr = keys.get(int(key))
        for mcid in walk.content_mcids.get(n, []):
            target = None
            if isinstance(arr, pikepdf.Array) and mcid < len(arr):
                elem = arr[mcid]
                if isinstance(elem, pikepdf.Dictionary):
                    target = tag_of.get(elem.objgen if elem.is_indirect else None)
            walk.parent_tree[(n, mcid)] = target


def walk(path: str) -> Walk:
    if "frozen" in path.lower():
        raise SystemExit(f"refusing a frozen path: {path}")
    out = Walk()
    with pikepdf.open(path) as pdf:
        for n, page in enumerate(pdf.pages, start=1):
            _read_content(page, n, out)
        tag_of = _walk_tree(pdf, out)
        _read_parent_tree(pdf, out, tag_of)
    return out


def _reached_text(w: Walk) -> bytes:
    return b"".join(w.pieces.get((p, m), b"") for p, m, _ in w.refs if isinstance(p, int))


def compare(before: Walk, after: Walk) -> list[str]:
    problems = [p for p in after.problems if p not in before.problems]
    if _reached_text(before) != _reached_text(after):
        a, b = _reached_text(before), _reached_text(after)
        k = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
        problems.append(f"text reached through the tags changed at byte {k}: {a[k:k + 40]!r} -> {b[k:k + 40]!r}")
    for n in before.outside:
        if before.outside[n] != after.outside.get(n):
            problems.append(f"page {n}: what is drawn outside every tag changed")
    times_before = Counter((p, m) for p, m, _ in before.refs)
    times_after = Counter((p, m) for p, m, _ in after.refs)
    for key in after.pieces:
        if times_after[key] > 1 and times_before[key] <= 1:
            problems.append(f"page {key[0]} MCID {key[1]} is reached {times_after[key]} times")
        if times_after[key] == 0 and (times_before[key] > 0 or key not in before.pieces):
            problems.append(f"page {key[0]} MCID {key[1]} is reached by no tag")
    tag_number_ok = {k for k, v in before.parent_tree.items()
                     if v is not None and any((p, m) == k and t == v for p, m, t in before.refs)}
    for (p, m, t) in after.refs:
        if not isinstance(p, int) or (p, m) not in after.parent_tree:
            continue
        if after.parent_tree[(p, m)] != t and ((p, m) in tag_number_ok or (p, m) not in before.pieces):
            problems.append(f"page {p} MCID {m}: the ParentTree does not point back to its tag")
    problems += _compare_tags(before.tags, after.tags)
    return problems


def _compare_tags(before: list, after: list) -> list[str]:
    """The after tags must be the before tags with only new Formula tags (each with an Alt) added; a tag moved
    under a new Formula goes one level deeper and nothing else changes."""
    problems = []
    a = [t[1:] for t in before]
    b = [t[1:] for t in after]
    added: set = set()
    i = 0
    for j, tag in enumerate(b):
        if i < len(a) and tag == a[i]:
            i += 1
        elif tag[0] == "/Formula" and tag[1]:
            added.add(j)
        else:
            problems.append(f"tag {j} {tag} is not the next old tag {a[i] if i < len(a) else None} nor a new Formula")
            break
    if not problems and i != len(a):
        problems.append(f"{len(a) - i} old tags are missing, first {a[i]}")
    if problems:
        return problems
    depth_after = _depth_without(after, added)
    if depth_after != [t[0] for t in before]:
        problems.append("a tag moved to another place in the tree")
    return problems


def _depth_without(tags: list, added: set) -> list[int]:
    out, open_added = [], []        # depths of added Formula tags above the current one
    for k, (depth, *_rest) in enumerate(tags):
        while open_added and open_added[-1] >= depth:
            open_added.pop()
        if k in added:
            open_added.append(depth)
            continue
        out.append(depth - len(open_added))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    args = ap.parse_args()
    problems = compare(walk(args.before), walk(args.after))
    print(json.dumps({"same": not problems, "problems": problems[:50]}, indent=1))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
