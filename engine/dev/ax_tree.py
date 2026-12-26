"""Dev only (fh1 job 180): run the two readers over the same PDFs and count whose words come out.

    .venv/bin/python engine/dev/ax_tree.py WORK_DIR            controls, both readers, table (one to two minutes)
    .venv/bin/python engine/dev/ax_tree.py WORK_DIR --table    only count again from the saved trees

    .venv/bin/python engine/dev/ax_tree.py WORK_DIR --compare [--table]   the same files fixed two ways: WORK_DIR/before/*.pdf
                                                               against WORK_DIR/after/*.pdf (fh2 job 230)

It reads the accessibility tree, the layer a screen reader reads from. It is NOT a screen reader test.
WORK_DIR needs orig/NAME.pdf and fixed/NAME.pdf for the three practice worksheets (python -m engine fix ...); the New York page
comes from web/public/samples. Results go to WORK_DIR/out. Not one file here is read from the frozen set.

Controls it makes in WORK_DIR:
  control-one.pdf    plain words, a real picture with an Alt, and a Formula with an Alt drawn as ONE marked piece
  control-two.pdf    the same page with the Formula drawn as TWO marked pieces
  ny-fixed-one-piece.pdf   the fixed New York page with each fraction's three pieces put inside one, nothing else changed
  ny-fixed-figure.pdf      that copy with the five tags called Figure instead of Formula
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import pikepdf
from pikepdf import Array, Dictionary, Name, String

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "web/public/samples"
WORKSHEETS = ["sm35-p9", "sis-mm5", "sm67-7p76"]


def control(out: Path, pieces: int) -> None:
    pdf = pikepdf.new()
    page = pdf.add_blank_page(page_size=(300, 300))
    red = pdf.make_stream(bytes([200, 30, 30]) * 64, Type=Name.XObject, Subtype=Name.Image, Width=8, Height=8, ColorSpace=Name.DeviceRGB, BitsPerComponent=8)
    font = pdf.make_indirect(Dictionary(Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.Helvetica, Encoding=Name.WinAnsiEncoding))
    page.obj.Resources = Dictionary(XObject=Dictionary(I=red), Font=Dictionary(F=font))
    top, bottom = b"BT /F 14 Tf 20 110 Td (4) Tj ET ", b"BT /F 14 Tf 20 94 Td (5) Tj ET "
    split = b"EMC /Formula <</MCID 3>> BDC " if pieces == 2 else b""
    page.obj.Contents = pdf.make_stream(
        b"/P <</MCID 0>> BDC BT /F 14 Tf 20 250 Td (Plain words before) Tj ET EMC "
        b"/Figure <</MCID 1>> BDC q 80 0 0 80 20 150 cm /I Do Q EMC "
        b"/Formula <</MCID 2>> BDC " + top + split + bottom + b"EMC")
    root = pdf.make_indirect(Dictionary(Type=Name.StructTreeRoot))
    doc = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name.Document, P=root))
    kids = [pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name(s), P=doc, Pg=page.obj, K=i)) for i, s in enumerate(["/P", "/Figure", "/Formula"])]
    kids[1].Alt, kids[2].Alt = String("control picture words"), String("control formula words")
    owners = list(kids)
    if pieces == 2:
        kids[2].K = Array([2, 3])
        owners.append(kids[2])
    doc.K, root.K = Array(kids), Array([doc])
    root.ParentTree = pdf.make_indirect(Dictionary(Nums=Array([0, Array(owners)])))
    page.obj.StructParents = 0
    pdf.Root.StructTreeRoot, pdf.Root.MarkInfo, pdf.Root.Lang = root, Dictionary(Marked=True), String("en-US")
    pdf.save(out)


def formulas(pdf: pikepdf.Pdf, tag: str = "/Formula") -> list:
    found = []

    def walk(e) -> None:
        if isinstance(e, Array):
            for x in e:
                walk(x)
        elif isinstance(e, Dictionary):
            if e.get("/S") == tag and "/Alt" in e:
                found.append(e)
            elif "/K" in e:
                walk(e.K)

    if "/StructTreeRoot" in pdf.Root:
        walk(pdf.Root.StructTreeRoot.get("/K"))
    return found


def pieces_of(formula) -> list[int | None]:
    """The marked pieces a Formula points at. None stands for another tag inside it (that is not the one-piece case)."""
    kids = formula.K if isinstance(formula.K, Array) else [formula.K]
    return [int(k) if not isinstance(k, Dictionary) else int(k.MCID) if "/MCID" in k else None for k in kids]


def one_piece(src: Path, out: Path) -> None:
    """One marked piece per Formula: drop its inner BDC/EMC pairs and open one around the smallest balanced run that holds them."""
    pdf = pikepdf.open(src)
    page = pdf.pages[0]
    ops = list(pikepdf.parse_content_stream(page))
    for f in formulas(pdf):
        ids = pieces_of(f)
        starts = {int(o.operands[1].MCID): i for i, o in enumerate(ops) if str(o.operator) == "BDC" and isinstance(o.operands[1], Dictionary) and "/MCID" in o.operands[1]}
        spans = [(starts[m], next(i for i in range(starts[m], len(ops)) if str(ops[i].operator) == "EMC")) for m in ids]
        a, b = min(s for s, _ in spans), max(e for _, e in spans)
        inside = {i for s in spans for i in s}

        def low(i: int, j: int, up: str, down: str) -> tuple[int, int]:
            depth = lowest = 0
            for o in ops[i : j + 1]:
                depth += (str(o.operator) == up) - (str(o.operator) == down)
                lowest = min(lowest, depth)
            return lowest, depth

        while any(low(a, b, u, d)[0] < 0 for u, d in (("q", "Q"), ("BT", "ET"))):
            a -= 1
        while any(low(a, b, u, d)[1] > 0 for u, d in (("q", "Q"), ("BT", "ET"))):
            b += 1
        assert not [i for i in range(a, b + 1) if str(ops[i].operator) in ("BDC", "BMC", "EMC") and i not in inside], "another tag's piece is in the way"
        body = [ops[i] for i in range(a, b + 1) if i not in inside]
        ops[a : b + 1] = [ops[spans[0][0]], *body, pikepdf.ContentStreamInstruction([], pikepdf.Operator("EMC"))]
        f.K = ids[0]
    page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(ops))
    # the dropped numbers no longer exist in the page, so their ParentTree slots are emptied
    keep = {pieces_of(f)[0] for f in formulas(pdf)}
    owners = {f.objgen for f in formulas(pdf)}

    def clear(node) -> None:
        for kid in node.get("/Kids", []):
            clear(kid)
        nums = node.get("/Nums", [])
        for i in range(1, len(nums), 2):
            if int(nums[i - 1]) == int(page.obj.StructParents):
                for m, owner in enumerate(nums[i]):
                    if isinstance(owner, Dictionary) and owner.objgen in owners and m not in keep:
                        nums[i][m] = None

    clear(pdf.Root.StructTreeRoot.ParentTree)
    pdf.save(out)


def as_figures(src: Path, out: Path) -> None:
    pdf = pikepdf.open(src)
    for f in formulas(pdf):
        f.S = Name.Figure
    pdf.save(out)


def flat(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\\n", " ")).strip()


def files(work: Path) -> dict[str, Path]:
    named = {"control-one": work / "control-one.pdf", "control-two": work / "control-two.pdf",
             "ny-original": SAMPLES / "ny2023-grade3-page9.pdf", "ny-fixed": SAMPLES / "baked/ny2023-grade3-page9-fixed.pdf",
             "ny-fixed-one-piece": work / "ny-fixed-one-piece.pdf", "ny-fixed-figure": work / "ny-fixed-figure.pdf"}
    for w in WORKSHEETS:
        named |= {f"{w}-original": work / "orig" / f"{w}.pdf", f"{w}-fixed": work / "fixed" / f"{w}.pdf"}
    return named


def read(work: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    control(work / "control-one.pdf", 1)
    control(work / "control-two.pdf", 2)
    one_piece(SAMPLES / "baked/ny2023-grade3-page9-fixed.pdf", work / "ny-fixed-one-piece.pdf")
    as_figures(work / "ny-fixed-one-piece.pdf", work / "ny-fixed-figure.pdf")
    named = files(work)
    links = work / "in"  # one clear name per file, so no two outputs share a name
    links.mkdir(exist_ok=True)
    for name, path in named.items():
        (links / f"{name}.pdf").write_bytes(path.read_bytes())

    chrome = subprocess.Popen(["node", str(ROOT / "engine/dev/ax_tree.mjs"), "pdf", str(out), *[str(links / f"{n}.pdf") for n in named]])
    subprocess.run(["swiftc", "-o", str(work / "ax_tree_pdfkit"), str(ROOT / "engine/dev/ax_tree.swift")], check=True)
    runs = {n: subprocess.Popen([str(work / "ax_tree_pdfkit"), str(links / f"{n}.pdf")], stdout=open(out / f"{n}.pdfkit.txt", "w"), stderr=subprocess.DEVNULL) for n in named}
    bad = [n for n, r in runs.items() if r.wait()]
    if chrome.wait() or bad:
        sys.exit(f"a reader failed: chromium {chrome.returncode}, pdfkit {bad}")


def shape(xml: str | bytes) -> tuple:
    """MathML without its spacing and namespaces: the tags and what is in them."""
    def of(e):
        return (e.tag.split("}")[-1], flat(e.text), *map(of, e))
    return of(ElementTree.fromstring(xml))


def handed_over(pdf: Path, out: Path) -> dict:
    """For every Formula tag with words: does each program hand over those words (or, in Firefox, the math that is in the
    file), and how many of the tags are one marked piece."""
    with pikepdf.open(pdf) as doc:
        tags = [(flat(str(f.Alt)), [shape(a.EF.F.read_bytes()) for a in f.get("/AF", [])]) for f in formulas(doc)]
        row, pages = {"math": len(tags)}, len(doc.pages)
    for key in ("firefox", "chromium", "chromium-pdftags"):
        said = json.loads((out / f"{pdf.stem}.{key}.json").read_text())
        if said.get("error"):               # it never answered: no number, not a zero
            row[key] = None
            continue
        nodes = said["nodes"]
        shown = sum(n["role"] == "region" and re.fullmatch(r"Page \d+", n.get("name") or "") is not None for n in nodes)
        assert shown == pages, f"{pdf}: {key} showed {shown} of {pages} pages"
        said = Counter(t for n in nodes for t in {flat(n.get("name")), flat(n.get("description"))} if t)
        maths = Counter(shape(n["mathml"]) for n in nodes if n.get("mathml"))
        row[key] = 0
        if key == "firefox":
            row["firefox math"] = 0         # math it can walk through, not only words
        for words, files in tags:
            found = next((m for m in files if maths[m]), None)
            if found is not None:
                maths[found] -= 1
                row[key] += 1
                row["firefox math"] += any(tag != "mtext" for tag, *_ in found[2:])
            elif said[words]:
                said[words] -= 1
                row[key] += 1
            elif key != "firefox":          # Chrome puts the words inside a longer line of text
                row[key] += (where := next((t for t in said if said[t] and f" {words} " in f" {t} "), None)) is not None
                if where is not None:
                    said[where] -= 1
                    said[f" {where} ".replace(f" {words} ", " ", 1).strip()] += 1
    lines = (out / f"{pdf.stem}.pdfkit.txt").read_text().splitlines()
    assert sum(x.strip().startswith("AXPage") for x in lines) == pages, f"{pdf}: PDFKit did not show every page"
    labels = Counter(flat(m[1]) for x in lines if (m := re.search(r' label="([^"]*)"', x)))
    row["pdfkit"] = sum((Counter(w for w, _ in tags) & labels).values())
    return row


def compare(work: Path, table_only: bool) -> None:
    sides = {side: sorted((work / side).glob("*.pdf")) for side in ("before", "after")}
    if not table_only:
        if not (work / "ax_tree_pdfkit").exists():
            subprocess.run(["swiftc", "-o", str(work / "ax_tree_pdfkit"), str(ROOT / "engine/dev/ax_tree.swift")], check=True)
        for side, pdfs in sides.items():        # one side after the other: both at once is too much for this computer
            out = work / f"out-{side}"
            out.mkdir(exist_ok=True)
            jobs = [subprocess.Popen(["node", str(ROOT / "engine/dev/ax_tree.mjs"), kind, str(out), *map(str, pdfs)]) for kind in ("firefox", "chromium")]
            jobs += [subprocess.Popen([str(work / "ax_tree_pdfkit"), str(p)], stdout=open(out / f"{p.stem}.pdfkit.txt", "w"), stderr=subprocess.DEVNULL) for p in pdfs]
            if any([j.wait() for j in jobs]):
                sys.exit("a reader failed")
    rows = {p.stem: {side: handed_over(work / side / p.name, work / f"out-{side}") for side in sides} for p in sides["before"]}
    (work / "compare.json").write_text(json.dumps(rows, indent=1) + "\n")
    none = lambda n: "-" if n is None else n        # noqa: E731
    keys = ("pdfkit", "firefox", "firefox math", "chromium", "chromium-pdftags")
    print(f"{'file':24}{'math':>6}" + "".join(f"{k:>20}" for k in keys) + "      (before > after)")
    for name, row in [*rows.items(), ("ALL", {side: Counter() for side in sides})]:
        if name == "ALL":
            row = {side: {k: sum(r[side][k] for r in rows.values() if None not in (r["before"][k], r["after"][k])) for k in ("math", *keys)} for side in sides}
        assert row["before"]["math"] == row["after"]["math"], name
        print(f"{name:24}{row['after']['math']:>6}" + "".join(f"{none(row['before'][k]):>12} >{none(row['after'][k]):>6}" for k in keys))


def main() -> None:
    work = Path(sys.argv[1]).expanduser()
    if "--compare" in sys.argv:
        return compare(work, "--table" in sys.argv)
    out, links, named = work / "out", work / "in", files(work)
    if "--table" not in sys.argv:
        read(work, out)
    rows = []
    for name in named:
        pdf = pikepdf.open(links / f"{name}.pdf")
        fs = formulas(pdf, "/Figure" if name == "ny-fixed-figure" else "/Formula")
        want = Counter(flat(str(f.Alt)) for f in fs)
        one = Counter(flat(str(f.Alt)) for f in fs if len(pieces_of(f)) == 1 and pieces_of(f) != [None])
        got = {}
        for key, tail in (("chromium", "chromium"), ("chromium_pdftags", "chromium-pdftags"), ("firefox", "firefox")):
            nodes = json.loads((out / f"{name}.{tail}.json").read_text())["nodes"]
            shown = sum(n["role"] == "region" and re.fullmatch(r"Page \d+", n.get("name") or "") is not None for n in nodes)
            assert shown == len(pdf.pages), f"{name}: {key} showed {shown} of {len(pdf.pages)} pages"
            got[key] = Counter(t for n in nodes for t in {flat(n.get("name")), flat(n.get("description"))} if t)
        lines = (out / f"{name}.pdfkit.txt").read_text().splitlines()
        assert sum(x.strip().startswith("AXPage") for x in lines) == len(pdf.pages), f"{name}: PDFKit did not show every page"
        got["pdfkit"] = Counter(flat(m[1]) for x in lines if (m := re.search(r' label="([^"]*)"', x)))
        row = {"file": name, "formula_tags": sum(want.values()), "in_one_piece": sum(one.values())}
        row |= {k: sum((want & g).values()) for k, g in got.items()}
        rows.append(row)
    (out / "counts.json").write_text(json.dumps(rows, indent=1) + "\n")
    print("Formula tags with an Alt (Figure tags in ny-fixed-figure), and how many of those Alts come out word for word:")
    print(f"{'file':22}" + "".join(f"{k:>18}" for k in list(rows[0])[1:]))
    for r in rows:
        print("".join([f"{r['file']:22}", *(f"{v:>18}" for v in list(r.values())[1:])]))


if __name__ == "__main__":
    main()
