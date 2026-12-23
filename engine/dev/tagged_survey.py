"""Dev only (fh4 job 040, step 1): how do files that already have tags hold their math?

    .venv/bin/python -m engine.dev.tagged_survey [--out docs/evidence/tagged-pages.json]

Practice files only: the DEV-3 worksheets (pages with labels, data/worksheets-files.csv split dev3) and the
Massachusetts 2021-2024 and New York 2023 state tests in ~/Hackathons/_data/forge (every page). It refuses any path
with "frozen" in it. For every math piece the engine finds on a page that already has tags it records, from the
file alone, where the tags put it:
- where:    "form" (drawn inside a Form XObject), "artifact" (marked as page decoration), "no_mcid" (text outside every
            tag), "no_parent_tree" (marked, but the page or its ParentTree does not say which tag owns it), "tagged"
- holder:   "own" (the marked pieces hold only this math), "mixed" (they also hold words)
- pieces:   how many marked pieces (MCIDs) the math spans
- role:     the standard role of the tag that owns it (RoleMap applied): P, Span, Figure, Formula, TD, ...
- placement: "inside_text" (the marking starts inside a BT..ET text block) or "wraps_text" (it wraps whole blocks)
- said:     "alt" / "actual_text" when a tag above the math (or a marked piece around it) carries words, "spoken" when
            those words say math ("over", "plus", "equals", ...), else "none"
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, IndirectObject

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "Hackathons/_data/forge"
DEV3 = DATA / "worksheets/dev3"
STATE = [f"ma{y}g{g}" for y in (2021, 2022, 2023, 2024) for g in (3, 4, 5, 6, 7, 8, 10)] + \
        [f"ny2023g{g}" for g in (3, 4, 5, 6, 7, 8)]
SPOKEN = re.compile(r"\b(over|plus|minus|times|equals?|divided|squared|cubed|power|root|percent|fraction|"
                    r"less than|greater than|negative|half|halves|thirds?|fourths?|fifths?|sixths?|"
                    r"sevenths?|eighths?|ninths?|tenths?)\b", re.I)


def _safe(path: Path) -> Path:
    if "frozen" in str(path).lower():
        raise SystemExit(f"refusing a frozen path: {path}")
    return path


def practice_jobs() -> list[tuple[str, str, list[int] | None]]:
    rows = list(csv.DictReader(open(REPO / "data/worksheets-files.csv")))
    dev3 = {r["doc"] for r in rows if r["split"] == "dev3"}
    pages = json.loads((REPO / "bench/worksheets-dev3-pages.json").read_text())
    by_doc: dict[str, set[int]] = {}
    for p in pages:
        if p["doc"] in dev3:
            by_doc.setdefault(p["doc"], set()).add(p["page"])
    jobs = [("dev3", str(_safe(DEV3 / f"{d}.pdf")), sorted(ps)) for d, ps in sorted(by_doc.items())]
    jobs += [("state", str(_safe(DATA / f"{d}.pdf")), None) for d in STATE if (DATA / f"{d}.pdf").exists()]
    return jobs


def _parent_array(reader: PdfReader, key) -> ArrayObject | None:
    root = reader.trailer["/Root"].get("/StructTreeRoot")
    if root is None or key is None:
        return None
    tree = root.get_object().get("/ParentTree")
    if tree is None:
        return None

    def find(node):
        node = node.get_object()
        nums = node.get("/Nums")
        if nums is not None:
            nums = nums.get_object()
            for i in range(0, len(nums) - 1, 2):
                if int(nums[i]) == int(key):
                    return nums[i + 1].get_object()
        for kid in node.get("/Kids", []) or []:
            lim = kid.get_object().get("/Limits")
            if lim is None or int(lim[0]) <= int(key) <= int(lim[1]):
                got = find(kid)
                if got is not None:
                    return got
        return None
    return find(tree)


def _std_role(reader: PdfReader, s) -> str:
    root = reader.trailer["/Root"]["/StructTreeRoot"].get_object()
    rolemap = root.get("/RoleMap")
    rolemap = rolemap.get_object() if rolemap is not None else {}
    seen = set()
    name = str(s)
    while name in rolemap and name not in seen:
        seen.add(name)
        name = str(rolemap[name])
    return name.lstrip("/")


def _mc_walk(ops):
    """Per operator: (stack of open marked sequences as (open index, tag, props, in_bt), in_bt)."""
    out, stack, in_bt = [], [], False
    for index, (operands, op) in enumerate(ops):
        if op == b"BT":
            in_bt = True
        elif op == b"ET":
            in_bt = False
        if op in (b"BDC", b"BMC"):
            props = operands[1] if op == b"BDC" and len(operands) > 1 else None
            stack.append((index, str(operands[0]) if operands else "", props, in_bt))
        out.append((tuple(stack), in_bt))
        if op == b"EMC" and stack:
            stack.pop()
    return out


def _words(d) -> str | None:
    if not isinstance(d, DictionaryObject):
        return None
    for key in ("/ActualText", "/Alt"):
        if key in d and str(d[key]).strip():
            return str(d[key])
    return None


def survey_doc(job) -> list[dict]:
    from engine import read
    from engine.glyphs import read_pages
    kind, path, pages = job
    data = Path(path).read_bytes()
    reader = PdfReader(path)
    tagged = "/StructTreeRoot" in reader.trailer["/Root"]
    rows = []
    if not tagged:
        return rows
    readings = read(data, Path(path).stem, pages)
    by_page: dict[int, list[dict]] = {}
    for r in readings:
        by_page.setdefault(r["page"], []).append(r)
    if not by_page:
        return rows
    for content in read_pages(data, sorted(by_page)):
        n = content.page
        page = reader.pages[n - 1]
        if "/StructParents" not in page and not any(g.mcid is not None for g in content.glyphs):
            continue   # today's fixer treats this page as untagged and writes into it
        ops = ContentStream(page.get_contents(), reader).operations
        walk = _mc_walk(ops)
        parents = _parent_array(reader, page.get("/StructParents"))
        for r in by_page[n]:
            rows.append({"kind": kind, "doc": Path(path).stem, "page": n, "id": r["id"], "status": r["status"],
                         **_classify(reader, content, ops, walk, parents, r)})
    return rows


def _classify(reader, content, ops, walk, parents, r) -> dict:
    glyphs = [content.glyphs[g["i"]] for g in r["glyphs"]]
    if any(g.op.stream != () for g in glyphs):
        return {"where": "form"}
    stacks = [walk[g.op.index][0] for g in glyphs]
    if any(any(t == "/Artifact" for _, t, _, _ in st) for st in stacks):
        return {"where": "artifact"}
    if any(g.mcid is None for g in glyphs):
        return {"where": "no_mcid"}
    mcids = sorted({g.mcid for g in glyphs})
    if parents is None or any(m >= len(parents) or parents[m] is None or
                              not isinstance(parents[m].get_object(), DictionaryObject) for m in mcids):
        return {"where": "no_parent_tree", "pieces": len(mcids)}
    mine = {g.i for g in glyphs}
    others = [g for g in content.glyphs if g.mcid in mcids and g.op.stream == () and g.i not in mine
              and g.visible and g.ch and g.ch.strip()]
    roles, said = set(), "none"
    for m in mcids:
        elem = parents[m].get_object()
        roles.add(_std_role(reader, elem.get("/S")))
        node = elem
        while isinstance(node, DictionaryObject) and node.get("/Type") != "/StructTreeRoot":
            w = _words(node)
            if w is not None:
                said = "spoken" if SPOKEN.search(w) else ("alt" if "/Alt" in node else "actual_text")
                break
            node = node.get("/P").get_object() if node.get("/P") is not None else None
    for st in stacks:
        for _, _, props, _ in st:
            w = _words(props.get_object() if isinstance(props, IndirectObject) else props)
            if w is not None and said == "none":
                said = "spoken" if SPOKEN.search(w) else "actual_text_piece"
    placements = set()
    for st in stacks:
        with_mcid = [s for s in st if isinstance(s[2], DictionaryObject) and "/MCID" in s[2]]
        if not with_mcid:
            placements.add("props_named")
            continue
        placements.add("inside_text" if with_mcid[-1][3] else "wraps_text")
    return {"where": "tagged", "holder": "mixed" if others else "own", "pieces": len(mcids),
            "role": "+".join(sorted(roles)), "placement": "+".join(sorted(placements)), "said": said}


def tally(rows: list[dict]) -> dict:
    out = {}
    for kind in ("dev3", "state"):
        part = [r for r in rows if r["kind"] == kind]
        tagged = [r for r in part if r["where"] == "tagged"]
        out[kind] = {
            "pieces": len(part), "ok": sum(r["status"] == "ok" for r in part),
            "docs": len({r["doc"] for r in part}), "pages": len({(r["doc"], r["page"]) for r in part}),
            "where": dict(Counter(r["where"] for r in part).most_common()),
            "holder": dict(Counter(r["holder"] for r in tagged).most_common()),
            "pieces_per_math": dict(Counter(str(r["pieces"]) for r in tagged).most_common()),
            "role": dict(Counter(r["role"] for r in tagged).most_common()),
            "placement": dict(Counter(r["placement"] for r in tagged).most_common()),
            "said": dict(Counter(r["said"] for r in tagged).most_common()),
            "shape": dict(Counter(f"{r['holder']}/{r['placement']}/{'one' if r['pieces'] == 1 else 'several'}"
                                  for r in tagged).most_common()),
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "docs/evidence/tagged-pages.json"))
    a = ap.parse_args()
    with ProcessPoolExecutor(2) as pool:
        rows = [row for part in pool.map(survey_doc, practice_jobs()) for row in part]
    result = {"tally": tally(rows), "rows": rows}
    Path(a.out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result["tally"], indent=1))


if __name__ == "__main__":
    main()
