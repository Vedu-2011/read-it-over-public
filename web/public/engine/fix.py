"""engine.fix(): write Formula tags with Alt text into a PDF without changing how any page looks."""
from __future__ import annotations

import io

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, DictionaryObject, NameObject, BooleanObject

from .drawings import unread_drawings
from .glyphs import read_pages
from .marking import PagePlan, mark_page
from .structure import StructEditor

FIX_VERSION = "rules-1"


def fix(pdf_bytes: bytes, readings: list[dict], answers: dict[str, str] | None = None) -> tuple[bytes, dict]:
    """readings: from engine.read(). answers: {reading id: words a person confirmed}; these are written even for
    readings the engine could not tell, and replace the engine's words for readings it could."""
    answers = answers or {}
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter(clone_from=reader)
    writer.pdf_header = reader.pdf_header        # pypdf would write %PDF-1.3 otherwise
    pages = read_pages(pdf_bytes)
    report = {"version": FIX_VERSION, "formulas_written": [], "formulas_skipped": [], "pages_tagged": [],
              "pages_already_tagged": [], "pages_picture_only": [], "pages_not_fixed": [], "pages_with_unread_drawings": [],
              "struct_tree_created": False, "marked_set": False}

    by_page: dict[int, list[dict]] = {}
    all_by_page: dict[int, list[dict]] = {}
    for r in readings:
        all_by_page.setdefault(r["page"], []).append(r)
        words = answers.get(r["id"]) or (r["speech"] if r["status"] == "ok" else None)
        if not words:
            report["formulas_skipped"].append({"id": r["id"], "why": r.get("why") or "no words"})
            continue
        by_page.setdefault(r["page"], []).append({**r, "alt": words})

    editor = StructEditor(writer)
    report["struct_tree_created"] = editor.created_tree
    covered_all = True
    for page_content in pages:
        n = page_content.page
        if page_content.images and not any(g.visible for g in page_content.glyphs):
            report["pages_picture_only"].append(n)            # a scan or a pasted picture: there is no text to fix
        page = writer.pages[n - 1]
        if page_content.broken:
            report["pages_not_fixed"].append({"page": n, "formulas": [r["id"] for r in by_page.get(n, [])],
                                              "why": BROKEN_WHY})
            for r in by_page.get(n, []):
                report["formulas_skipped"].append({"id": r["id"], "why": "page_commands_broken"})
            continue
        if "/StructParents" in page or any(g.mcid is not None for g in page_content.glyphs):
            if n in by_page:
                report["pages_already_tagged"].append(n)
                for r in by_page[n]:
                    report["formulas_skipped"].append({"id": r["id"], "why": "page_already_tagged"})
            continue
        drawings = unread_drawings(page_content, all_by_page.get(n, []))
        if drawings:
            report["pages_with_unread_drawings"].append({"page": n, "drawings": drawings})
        if not page_content.glyphs:
            continue
        plan, alts, ids = _plan(page_content, by_page.get(n, []), report)
        in_forms = [r["id"] for r in by_page.get(n, []) if r["id"] not in ids.values() and _in_form(page_content, r)]
        if in_forms:
            report["pages_not_fixed"].append({"page": n, "formulas": in_forms, "why": FORM_WHY})
        content = ContentStream(page.get_contents(), writer)
        new_ops, units = mark_page(list(content.operations), page_content, plan)
        if not units:
            covered_all = False
            continue
        content.operations = new_ops
        # A new stream object for every page: replace_contents would rewrite a stream other pages share.
        page[NameObject("/Contents")] = writer._add_object(content)
        info = editor.add_page(n, page.indirect_reference, units, alts)
        report["pages_tagged"].append({"page": n, **info})
        report["formulas_written"].extend(ids[f] for f in sorted({u.owner[1] for u in units if u.owner[0] == "f"}))

    catalog = writer._root_object
    mark_info = catalog.get("/MarkInfo")
    mark_info = mark_info.get_object() if mark_info is not None else None
    already_marked = mark_info is not None and mark_info.get("/Marked") == True  # noqa: E712 (pypdf BooleanObject)
    if covered_all and not already_marked:
        if mark_info is None:
            catalog[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): BooleanObject(True)})
        else:
            mark_info[NameObject("/Marked")] = BooleanObject(True)
        report["marked_set"] = True
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue(), report


BROKEN_WHY = ("some drawing commands on this page are malformed; rewriting them could change how the page looks, so "
              "nothing on it was tagged")
FORM_WHY = ("the math is inside a drawn group (a Form XObject) that the page reuses; a tag written inside it could "
            "also land on every other place that draws the same group, so this math was left as plain text")


def _in_form(page_content, r: dict) -> bool:
    return any(page_content.glyphs[g["i"]].op.stream != () for g in r["glyphs"]) or \
        any(page_content.lines[k].op.stream != () for k in _bar_lines(r["tree"]))


def _plan(page_content, readings: list[dict], report: dict) -> tuple[PagePlan, dict[int, str], dict[int, str]]:
    owners: dict[int, int] = {}
    bars: dict[int, tuple[int, int]] = {}
    alts: dict[int, str] = {}
    ids: dict[int, str] = {}
    for f, r in enumerate(readings):
        glyph_ids = [g["i"] for g in r["glyphs"]]
        line_ids = _bar_lines(r["tree"])
        if _in_form(page_content, r):
            report["formulas_skipped"].append({"id": r["id"], "why": "inside_form_xobject"})
            continue
        if any(i in owners for i in glyph_ids):
            report["formulas_skipped"].append({"id": r["id"], "why": "glyph_in_two_formulas"})
            continue
        for i in glyph_ids:
            owners[i] = f
        for ln in (page_content.lines[k] for k in line_ids):
            bars[ln.start] = (ln.op.index, f)
        alts[f] = r["alt"]
        ids[f] = r["id"]
    after: dict[int, list[int]] = {}
    for f in alts:
        host = _host_glyph(page_content, owners, readings[f]["bbox"])
        if host is not None:
            after.setdefault(host, []).append(f)
    forms = {path[0] for path in page_content.forms if any(g.op.stream[:1] == path[:1] for g in page_content.glyphs)}
    return PagePlan(owners=owners, bars=bars, form_names_with_text=forms, after=after), alts, ids


HOST_OVERLAP = 0.5     # share of the glyph's height that must sit inside the formula's height
HOST_REACH = 3.0       # em: how far left of the formula the host glyph may end
HOST_SLACK = 0.25      # em: the host may end this far inside the formula's left edge


def _host_glyph(page_content, owners: dict[int, int], bbox) -> int | None:
    """The word glyph a formula is read after: the nearest visible, non-space, non-formula glyph of the page's
    own content that ends just left of the formula on the same line. None if the formula starts a line."""
    fx0, fy0, fx1, fy1 = bbox
    best = None
    for g in page_content.glyphs:
        if g.i in owners or g.op.stream != () or not g.visible or not g.ch or not g.ch.strip():
            continue
        x0, y0, x1, y1 = g.bbox
        height = max(y1 - y0, 1e-6)
        overlap = min(y1, fy1) - max(y0, fy0)
        if overlap < HOST_OVERLAP * height:
            continue
        em = max(g.size, 1.0)
        if x1 > fx0 + HOST_SLACK * em or fx0 - x1 > HOST_REACH * em:
            continue
        if best is None or x1 > best.bbox[2]:
            best = g
    return None if best is None else best.i


def _bar_lines(tree: dict) -> list[int]:
    out = []
    stack = [tree]
    while stack:
        node = stack.pop()
        if node["t"] in ("frac", "root", "text") and "line" in node:
            out.append(node["line"])
        for key in ("n", "d", "b", "e", "s", "c", "w", "f", "i"):
            child = node.get(key)
            if isinstance(child, dict):
                stack.append(child)
        if node["t"] == "row":
            stack.extend(node["c"])
    return out
