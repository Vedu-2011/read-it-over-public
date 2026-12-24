"""Turn what the outside readers said into yes / no / cannot tell counts and before-vs-after checks.

Called by run.py. A "sure reading" is one the engine marked status "ok". For each one the fix wrote:
  found   the reader gives the reading's words as the Alt of one tag on that page,
  once    exactly as many tags carry those words as the engine wrote on that page (no copy, none lost),
  place   the words the reader gives just before the tag sit before the formula on the page and the words just
          after it sit after it (same line: left to right; else top to bottom, from the reader's own boxes), or
          before + the tag's glyphs + after appear back to back in the same reader's text of the ORIGINAL page.
yes = found, once, and both sides by page position (or the page edge);
kept order = found and once, but one side only matches the ORIGINAL file's own order (the fix did not move it, and
          the reader's boxes do not confirm it is the page order);
no = any fails; cannot tell = the reader could not open the file or gave no words to compare.
Sure readings the engine chose not to write (page already tagged, broken page, ...) are counted apart, with why.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

CONTEXT = 8          # non-space characters of text compared on each side of a formula
TAG_READERS = ("pdf.js tag tree", "PDFium tag tree", "Apple CoreGraphics tag tree")
TEXT_READERS = ("Chrome accessibility tree", "macOS PDFKit text")
MARKED = {b"BDC", b"BMC", b"EMC"}


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def load(out: Path, name: str):
    p = out / name
    return json.loads(p.read_text()) if p.exists() else None


# ---------- per-reader page views ----------

def unit(kind: str, text: str, boxes: list, alt: str | None = None, role: str | None = None) -> dict:
    """boxes: the reader's box of every text piece under the unit, in drawing order."""
    return {"kind": kind, "text": text, "boxes": [b for b in boxes if b], "alt": alt, "role": role}


def is_formula(u: dict, words: str) -> bool:
    return u["kind"] == "alt" and u["alt"] == words and u.get("role") == "Formula"


def union(boxes: list) -> list[float] | None:
    b = [x for x in boxes if x]
    if not b:
        return None
    return [min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)]


def tag_units(reader: str, data: dict, fixed: str, page: int, pdfium: dict | None) -> list[dict] | None:
    """Units in tag order: text (its glyphs) or alt (the Alt words, its glyphs as text), each with the reader's boxes.
    None if the reader could not open the file. Apple's units take their glyphs and boxes from PDFium by mark id."""
    entry = (data or {}).get("files", {}).get(fixed)
    if reader == "Apple CoreGraphics tag tree":
        pf = (pdfium or {}).get("files", {}).get(fixed)
        if not entry or not entry.get("opened") or not pf or pf.get("error"):
            return None
        if page > len(pf["pages"]):
            return None
        texts = pf["pages"][page - 1].get("mcid_text", {})
        boxes = pf["pages"][page - 1].get("mcid_boxes", {})
        out = []
        for u in entry["seq"].get(str(page), []):
            if "alt" in u:
                ms = [str(m) for m in u.get("mcids", [])]
                out.append(unit("alt", "".join(texts.get(m, "") for m in ms),
                                [b for m in ms for b in boxes.get(m, [])], u["alt"], u.get("role")))
            else:
                out.append(unit("text", texts.get(str(u["mc"]), ""), boxes.get(str(u["mc"]), [])))
        return out
    if not entry or entry.get("error") or page > len(entry["pages"]):
        return None
    pg = entry["pages"][page - 1]
    boxes = pg.get("mcid_boxes", {})
    out = []
    for u in pg["seq"]:
        if reader == "PDFium tag tree":
            ms = [str(m) for m in u.get("mcids", [])] if u["kind"] == "alt" else [str(u.get("mcid"))]
            bx = [b for m in ms for b in boxes.get(m, [])]
        else:
            bx = u.get("boxes", [])
        if u["kind"] == "alt":
            out.append(unit("alt", u.get("inner", ""), bx, u["alt"], u.get("role")))
        else:
            out.append(unit("text", u.get("text", ""), bx))
    return out


def page_text(reader: str, data: dict, key: str, page: int) -> str | None:
    entry = (data or {}).get("files", {}).get(key)
    if not entry or entry.get("error") or entry.get("opened") is False:
        return None
    pages = entry.get("pages") or []
    # Chromium lists only the page regions it built, so match on the page number when the reader gives one.
    p = next((x for x in pages if x.get("page") == page), None)
    if p is None:
        return None
    return "".join(p.get("text") or p.get("stream") or [])


def context(units: list[dict], i: int) -> tuple[str, str]:
    before = squash("".join(u["text"] for u in units[:i]))[-CONTEXT:]
    after = squash("".join(u["text"] for u in units[i + 1:]))[:CONTEXT]
    return before, after


def neighbour(units: list[dict], i: int, step: int) -> list[float] | None:
    """Box of the nearest text piece read just before (step -1) or just after (step +1) unit i."""
    j = i + step
    while 0 <= j < len(units):
        if units[j]["text"].strip() and units[j]["boxes"]:
            return units[j]["boxes"][-1 if step < 0 else 0]
        j += step
    return None


def reads_before(x: list[float], y: list[float]) -> bool:
    """Page reading order from boxes (PDF units, y up): on the same line, left first; otherwise the higher line."""
    overlap = min(x[3], y[3]) - max(x[1], y[1])
    if overlap > 0.5 * min(x[3] - x[1], y[3] - y[1]):
        return (x[0] + x[2]) / 2 <= (y[0] + y[2]) / 2
    return (x[1] + x[3]) / 2 > (y[1] + y[3]) / 2


def place(units: list[dict], i: int, original: str) -> tuple[bool | None, str]:
    """Each side is right if the words read there sit on that side of the formula on the page (reader's boxes), or
    if those words already came right there, next to the formula's glyphs, in the reader's text of the ORIGINAL file
    (the fix kept the file's own order). Returns (ok, how)."""
    pre, post = context(units, i)
    inner = squash(units[i]["text"])
    me, prev, nxt = union(units[i]["boxes"]), neighbour(units, i, -1), neighbour(units, i, 1)
    how = []
    for side, words, box, ordered in (("before", pre, prev, lambda: reads_before(prev, me)),
                                      ("after", post, nxt, lambda: reads_before(me, nxt))):
        if not words:
            how.append("edge")
        elif box is None:
            return None, f"no box for the words read {side} it"
        elif me and ordered():
            how.append("page position")
        elif inner and (pre + inner if side == "before" else inner + post) in original:
            how.append("file order")
        else:
            where = f" (boxes {[round(v, 1) for v in box]} vs {[round(v, 1) for v in me]})" if me else " (no box)"
            return False, f"the words read {side} it ('{words}') are not {side} it on the page{where}"
    return True, " + ".join(how)


def natural(rid: str) -> list:
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", rid)]


def pair(group: list[dict], units: list[dict], idx: list[int]) -> list[tuple[dict, int]]:
    """Readings with the same words on one page: pair each tag with the reading whose glyphs match, else in order."""
    left = sorted(group, key=lambda r: natural(r["id"]))
    out = []
    for i in idx:
        match = next((r for r in left if squash(r.get("glyph_text")) == squash(units[i]["text"])), left[0])
        left.remove(match)
        out.append((match, i))
    return out


# ---------- the yes / no / cannot tell check ----------

def check_tags(units, before_text, readings: list[dict]) -> dict[str, tuple[str, str]]:
    """readings: the written sure readings of ONE page. Returns id -> (verdict, why)."""
    if units is None or before_text is None:
        return {r["id"]: ("cannot tell", "reader could not open the file") for r in readings}
    original = squash(before_text)
    by_words = defaultdict(list)
    for r in readings:
        by_words[r["speech"]].append(r)
    out = {}
    for words, group in by_words.items():
        idx = [i for i, u in enumerate(units) if is_formula(u, words)]
        if not idx:
            for r in group:
                out[r["id"]] = ("no", "words not found on a Formula tag")
            continue
        if len(idx) != len(group):
            for r in group:
                out[r["id"]] = ("no", f"found {len(idx)} times, engine wrote {len(group)}")
            continue
        for r, i in pair(group, units, idx):
            if not units[i]["text"].strip() and not units[i]["boxes"]:
                out[r["id"]] = ("cannot tell", "reader gave no glyphs or box under the tag")
                continue
            ok, why = place(units, i, original)
            if ok is None:
                out[r["id"]] = ("cannot tell", why)
                continue
            verdict = ("kept order" if "file order" in why else "yes") if ok else "no"
            out[r["id"]] = (verdict, why if ok else "place: " + why)
    return out


def check_text(after: str | None, before: str | None, readings: list[dict]) -> dict:
    """Text-only readers (no tag tree): do the words show up at all in the page text after the fix?"""
    if after is None or before is None:
        return {r["id"]: ("cannot tell", "reader could not open the file") for r in readings}
    a, b = after.lower(), before.lower()
    out = {}
    for r in readings:
        w = r["speech"].lower()
        out[r["id"]] = ("yes", "") if a.count(w) > b.count(w) else \
            ("no", "words not in this reader's text (it does not read Alt)")
    return out


# ---------- before vs after ----------

def same(a, b) -> bool:
    return json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)


def link_view(links: list) -> list:
    # pdf.js gives a page destination as object numbers, which may be renumbered; keep the page part stable.
    return [re.sub(r'"num":\d+,"gen":\d+', '"ref"', l) if isinstance(l, str) else l for l in links or []]


def doc_view(reader: str, entry: dict | None) -> dict | None:
    if not entry or entry.get("error") or entry.get("opened") is False:
        return None
    pages = entry.get("pages") or []
    v = {"pages": len(pages), "text": ["".join(p.get("text") or p.get("stream") or []) for p in pages]}
    if reader == "Chrome accessibility tree":
        return v
    meta = entry.get("meta") or entry
    v.update({"links": [link_view(p.get("links")) for p in pages], "title": meta.get("title"),
              "lang": meta.get("lang"), "bookmarks": meta.get("outline"), "labels": meta.get("labels")})
    if reader == "pdf.js":
        v["fields"] = meta.get("fields")
    if reader == "macOS PDFKit":
        v["fields"] = [p.get("fields") for p in pages]
    return v


def compare_doc(reader: str, a: dict | None, b: dict | None) -> dict:
    if a is None or b is None:
        return {"_": "could not open" + (" before" if a is None else "") + (" after" if b is None else "")}
    out = {}
    for k in a:
        if k == "text":
            bad = [i + 1 for i, (x, y) in enumerate(zip(a[k], b.get(k, []))) if x != y]
            moved = [n for n in bad if Counter(squash(a[k][n - 1])) == Counter(squash(b[k][n - 1]))]
            if not bad and len(a[k]) == len(b.get(k, [])):
                out[k] = "same"
            elif not bad:
                out[k] = f"page count {len(a[k])} -> {len(b.get(k, []))}"
            elif moved == bad:
                out[k] = f"same letters, different order on {len(bad)} pages {bad[:10]}"
            else:
                out[k] = f"differs on {len(bad)} pages {bad[:10]} (same letters, new order on {len(moved)} of them)"
        elif a[k] is not None or b.get(k) is not None:
            out[k] = "same" if same(a[k], b.get(k)) else f"before {str(a[k])[:80]} / after {str(b.get(k))[:80]}"
    return out


def old_tags_kept(data: dict, orig: str, fixed: str) -> list[int] | str:
    """Pages the original already had tags on: their tag sequence must be the same after the fix."""
    a, b = data["files"].get(orig), data["files"].get(fixed)
    if not a or not b or a.get("error") or b.get("error"):
        return "could not open"
    strip = lambda seq: [{k: v for k, v in u.items() if k != "id"} for u in seq]
    return [p["page"] for p, q in zip(a["pages"], b["pages"]) if p["seq"] and strip(p["seq"]) != strip(q["seq"])]


SHOW = {b"TJ", b"Tj"}


def drawing_ops(reader, n: int, join_text: bool) -> list:
    """Page n's drawing commands without tag marks. join_text: runs of text-showing commands become one list of glyph
    bytes and spacing numbers, so a text array cut into pieces at a tag edge compares equal to the uncut one."""
    from pypdf.generic import ContentStream

    c = reader.pages[n - 1].get_contents()
    if c is None:
        return []
    out = []
    for operands, op in ContentStream(c, reader).operations:
        if op in MARKED:
            continue
        if not (join_text and op in SHOW):
            out.append((op, [num(v) for v in operands]))
            continue
        if not out or out[-1][0] != "show":
            out.append(("show", []))
        flat = out[-1][1]
        for v in (list(operands[0]) if op == b"TJ" else operands[:1]):
            if isinstance(v, (str, bytes)):
                b = getattr(v, "original_bytes", None) or (v if isinstance(v, bytes) else v.encode("latin-1", "replace"))
                if flat and isinstance(flat[-1], bytes):
                    flat[-1] += b
                else:
                    flat.append(bytes(b))
            else:
                flat.append(num(v))
    return out


def drawing_check(orig: Path, fixed: Path) -> dict:
    """Every page: are the drawing commands the same once tag marks are left out? exact, or the same glyphs and spacing
    in the same order with text arrays cut into pieces (the fix cuts them at a formula's edge), or different."""
    import pypdf

    ra, rb = pypdf.PdfReader(orig), pypdf.PdfReader(fixed)
    pages = min(len(ra.pages), len(rb.pages))
    exact, split = 0, []
    different = [] if len(ra.pages) == len(rb.pages) else [f"page count {len(ra.pages)} -> {len(rb.pages)}"]
    for n in range(1, pages + 1):
        if drawing_ops(ra, n, False) == drawing_ops(rb, n, False):
            exact += 1
        elif drawing_ops(ra, n, True) == drawing_ops(rb, n, True):
            split.append(n)
        else:
            different.append(n)
    return {"pages": pages, "exact": exact, "text_arrays_split": split, "different": different}


def num(v):
    try:
        return round(float(v), 6)
    except (TypeError, ValueError):
        return str(v)


QPDF_RANK = {0: 0, 3: 1, 2: 2}   # qpdf --check exit: 0 clean, 3 warnings, 2 errors


def warning_notes(w: dict) -> list[str]:
    """Each way the fixed file opens with more trouble than the original, plus veraPDF opening only one of them."""
    if not w:
        return []
    notes = []
    qa, qb = (QPDF_RANK.get(x, 3) for x in w["qpdf_exit"])
    if qb > qa:
        notes.append(f"qpdf exit {w['qpdf_exit'][0]} → {w['qpdf_exit'][1]}")
    if w["qpdf_warnings"][1] > w["qpdf_warnings"][0] or w["qpdf_new_warnings"]:
        notes.append(f"qpdf warnings {w['qpdf_warnings'][0]} → {w['qpdf_warnings'][1]}, new: {w['qpdf_new_warnings']}")
    ea, eb = w["vera_error"]
    if ea and eb:
        notes.append("veraPDF could not open either file")
    elif eb and not ea:
        notes.append(f"veraPDF could not open the fixed file: {str(eb)[:80]}")
    elif ea and not eb:
        notes.append(f"veraPDF could not open the original ({str(ea)[:60]}...); it opens the fixed file: "
                     f"{w['vera_failed_rules'][1]} failed rules")
    elif w["vera_new_rules"] or w.get("vera_rules_up") or \
            (w["vera_failed_checks"][1] or 0) > (w["vera_failed_checks"][0] or 0):
        notes.append(f"veraPDF rules {w['vera_failed_rules'][0]} → {w['vera_failed_rules'][1]} (new "
                     f"{w['vera_new_rules']}, gone {w['vera_gone_rules']}), failed checks "
                     f"{w['vera_failed_checks'][0]} → {w['vera_failed_checks'][1]}"
                     + (f", more failed checks on rules {w['vera_rules_up']}" if w.get("vera_rules_up") else ""))
    return notes


# ---------- the whole run ----------

def analyse(out: Path, names: list[str]) -> dict:
    from .explain import explain, formula_checks, publisher_order  # explain uses this module's helpers

    files = out / "files"
    pdfjs, pdfium, apple, chrome = (load(out, f) for f in ("pdfjs.json", "pdfium.json", "apple.json", "chrome.json"))
    pix_pdfium, checkers = load(out, "pdfium-pixels.json"), load(out, "checkers.json")
    per_file, notes = {}, []
    for name in names:
        orig, fixed = f"{name}.orig.pdf", f"{name}.fixed.pdf"
        readings = [json.loads(l) for l in (files / f"{name}.readings.jsonl").read_text().splitlines() if l]
        report = json.loads((files / f"{name}.report.json").read_text())
        sure = {r["id"]: r for r in readings if r["status"] == "ok"}
        written = [sure[i] for i in report["formulas_written"] if i in sure]
        not_written = Counter(s["why"] for s in report["formulas_skipped"] if s["id"] in sure)
        by_page = defaultdict(list)
        for r in written:
            by_page[r["page"]].append(r)

        verdicts: dict[str, dict[str, tuple[str, str]]] = {}
        for reader, data in zip(TAG_READERS, (pdfjs, pdfium, apple)):
            words_from = pdfium if reader != "pdf.js tag tree" else pdfjs
            v = {}
            for page, group in by_page.items():
                units = tag_units(reader, data, fixed, page, pdfium)
                v.update(check_tags(units, page_text(reader, words_from, orig, page), group))
            verdicts[reader] = v
        for reader, data in zip(TEXT_READERS, (chrome, apple)):
            v = {}
            for page, group in by_page.items():
                v.update(check_text(page_text(reader, data, fixed, page), page_text(reader, data, orig, page), group))
            verdicts[reader] = v

        order = publisher_order(pdfjs, orig, fixed, set(by_page))
        formulas = formula_checks(pdfjs, orig, fixed, written)
        # a page where a Formula swallowed other words keeps its word order but is not "kept": judge it the usual way
        kept_pages = set(order.get("same", [])) - {x["page"] for x in formulas["holding_other_words"]}
        causes = explain(pdfium, fixed, by_page, {r: verdicts[r] for r in TAG_READERS}, kept_pages)

        views = {}
        for reader, data in (("pdf.js", pdfjs), ("PDFium", pdfium), ("macOS PDFKit", apple),
                             ("Chrome accessibility tree", chrome)):
            if data is None:
                continue
            files_ = data.get("files", {})
            views[reader] = compare_doc(reader, doc_view(reader, files_.get(orig)), doc_view(reader, files_.get(fixed)))
        kept = {"pdf.js": old_tags_kept(pdfjs, orig, fixed) if pdfjs else None,
                "PDFium": old_tags_kept(pdfium, orig, fixed) if pdfium else None}

        pictures = {"PDFium": (pix_pdfium or {}).get("pictures", {}).get(orig),
                    "CoreGraphics": (apple or {}).get("pictures", {}).get(orig)}
        changed_pages = sorted({d["page"] for p in pictures.values() if p and "pages_different" in p
                                for d in p["pages_different"]})
        drawing = drawing_check(files / orig, files / fixed)
        cut = set(drawing["text_arrays_split"])
        # Page text that changed in a way the cut text arrays do not explain: any change on a page with no cut, and
        # on a cut page any change in which letters are there (a cut may only reorder them). A page-count change is
        # listed as text too.
        text_off_cut = {}
        for reader, data in (("PDFium", pdfium), ("Chrome accessibility tree", chrome)):
            va, vb = (doc_view(reader, (data or {}).get("files", {}).get(k)) for k in (orig, fixed))
            if va and vb:
                ta, tb = va["text"], vb["text"]
                unexplained = [i + 1 for i, (x, y) in enumerate(zip(ta, tb))
                               if x != y and not (i + 1 in cut and Counter(squash(x)) == Counter(squash(y)))]
                if len(ta) != len(tb):
                    unexplained.append(f"page count {len(ta)} -> {len(tb)}")
                text_off_cut[reader] = unexplained

        warn = {}
        if checkers:
            qa, qb = checkers["qpdf"].get(orig, {}), checkers["qpdf"].get(fixed, {})
            va, vb = checkers["verapdf"].get(orig, {}), checkers["verapdf"].get(fixed, {})
            warn = {"qpdf_exit": [qa.get("exit"), qb.get("exit")],
                    "qpdf_warnings": [len(qa.get("warnings", [])), len(qb.get("warnings", []))],
                    "qpdf_new_warnings": sorted(set(qb.get("warnings", [])) - set(qa.get("warnings", [])))[:5],
                    "vera_error": [va.get("error"), vb.get("error")],
                    "vera_failed_rules": [len(va.get("failed_rules", [])), len(vb.get("failed_rules", []))],
                    "vera_new_rules": sorted(set(vb.get("failed_rules", [])) - set(va.get("failed_rules", []))),
                    "vera_gone_rules": sorted(set(va.get("failed_rules", [])) - set(vb.get("failed_rules", []))),
                    "vera_failed_checks": [va.get("failed_checks"), vb.get("failed_checks")],
                    "vera_rules_up": sorted(k for k, n in (vb.get("failed_checks_by_rule") or {}).items()
                                            if "failed_checks_by_rule" in va
                                            and n > va["failed_checks_by_rule"].get(k, 0)),
                    "vera_by_rule_saved": "failed_checks_by_rule" in va and "failed_checks_by_rule" in vb}

        per_file[name] = {
            "sure": len(sure), "written": len(written), "sure_not_written": dict(not_written),
            "verdicts": {r: {i: list(x) for i, x in v.items()} for r, v in verdicts.items()},
            "counts": {r: dict(Counter(x[0] for x in v.values())) for r, v in verdicts.items()},
            "causes": causes, "publisher_order_kept": order, "formula_checks": formulas,
            "drawn_text_changed_not_by_cut": text_off_cut,
            "before_after": views, "old_tags_changed_on_pages": kept, "pictures": pictures,
            "drawing_commands": drawing, "picture_pages_changed": changed_pages, "warnings": warn,
            "report": {k: report[k] for k in ("pages_tagged", "pages_already_tagged", "pages_picture_only",
                                              "pages_not_fixed", "struct_tree_created", "marked_set")},
        }
    readers = {k: (d or {}).get("reader") for k, d in
               (("pdf.js", pdfjs), ("PDFium", pdfium), ("Apple", apple), ("Chrome", chrome))}
    return {"readers": readers, "files": per_file, "notes": notes,
            "pixels": {"PDFium": (pix_pdfium or {}).get("renderer"), "dpi": 150}}


def summary(result: dict) -> dict:
    """results.json without the per-reading yes verdicts: counts, every no / cannot tell with reason and cause,
    before vs after, pictures and warnings. Small enough to keep in the repo."""
    files = {}
    for name, f in result["files"].items():
        keep = {k: v for k, v in f.items() if k != "verdicts"}
        keep["not_yes"] = {r: {i: v + ([f["causes"].get(r, {}).get(i)] if r in f["causes"] else [])
                               for i, v in rv.items() if v[0] in ("no", "cannot tell")}
                           for r, rv in f["verdicts"].items() if r in TAG_READERS}
        files[name] = keep
    return {**{k: v for k, v in result.items() if k != "files"}, "files": files}


# ---------- markdown ----------

def tables(result: dict) -> str:
    files = result["files"]
    readers = list(TAG_READERS + TEXT_READERS)
    lines = [f"Engine {result.get('engine', '?')} ({result.get('engine_ref', '')}; engine/ git tree "
             f"{result.get('engine_tree', '?')}), {len(files)} practice files.", ""]
    total = {r: Counter() for r in readers}
    for f in files.values():
        for r in readers:
            total[r].update(f["counts"].get(r, {}))
    sure = sum(f["sure"] for f in files.values())
    written = sum(f["written"] for f in files.values())
    skipped = Counter()
    for f in files.values():
        skipped.update(f["sure_not_written"])
    lines += [f"Sure readings: {sure}. Written into the fixed files: {written}. Not written on purpose: "
              + (", ".join(f"{v} ({k})" for k, v in skipped.items()) or "none") + ".", "",
              "| Reader | yes | kept order | no | cannot tell |", "|---|---:|---:|---:|---:|"]
    for r in readers:
        lines.append(f"| {r} | {total[r]['yes']} | {total[r]['kept order']} | {total[r]['no']} | "
                     f"{total[r]['cannot tell']} |")
    lines += ["", "Per file (yes / kept order / no / cannot tell):", "",
              "| File | sure | written | " + " | ".join(readers) + " |", "|---|---:|---:|" + "---|" * len(readers)]
    for name, f in files.items():
        cells = [" / ".join(str(f["counts"].get(r, {}).get(v, 0)) for v in ("yes", "kept order", "no", "cannot tell"))
                 for r in readers]
        lines.append(f"| {name} | {f['sure']} | {f['written']} | " + " | ".join(cells) + " |")

    from .explain import CAUSES
    why_no = {r: Counter() for r in TAG_READERS}
    for f in files.values():
        for r in TAG_READERS:
            why_no[r].update(f.get("causes", {}).get(r, {}).values())
    kinds = list(CAUSES) + sorted({k for c in why_no.values() for k in c} - set(CAUSES))
    lines += ["", "Why each no (place failures):", "", "| Reader | " + " | ".join(kinds) + " |",
              "|---|" + "---:|" * len(kinds)]
    for r in TAG_READERS:
        lines.append(f"| {r} | " + " | ".join(str(why_no[r][k]) for k in kinds) + " |")

    kept = [f.get("publisher_order_kept", {}) for f in files.values()]
    n_same, n_diff = sum(len(k.get("same", [])) for k in kept), sum(len(k.get("differ", [])) for k in kept)
    lines += ["", f"Pages the publisher had already tagged that the fix wrote a formula on: {n_same + n_diff}; the fixed tag tree "
              f"holds the same words in the same order (pdf.js): {n_same}."]
    for name, f in files.items():
        if f.get("publisher_order_kept", {}).get("differ"):
            lines.append(f"- {name}: word order differs on pages {f['publisher_order_kept']['differ']}")
    fc = [(name, f.get("formula_checks", {})) for name, f in files.items()]
    holding = [(n, x) for n, c in fc for x in c.get("holding_other_words", [])]
    stray = [(n, x) for n, c in fc for x in c.get("no_reading_on_page", [])]
    lines += ["", f"Formulas holding more letters than the engine read (other words hidden behind the Alt): "
              f"{len(holding)}."] + [f"- {n} p{x['page']}: \"{x['alt']}\" holds {x['inner']!r}" for n, x in holding]
    lines += ["", f"New Formulas pdf.js lists on a page with no written reading for their words: {len(stray)}."] + [
        f"- {n} p{x['page']}: \"{x['alt']}\" (words held: {x['inner']!r}; readings with these words: "
        f"{', '.join(x['readings_with_these_words']) or 'none'})" for n, x in stray]
    off = [(n, r, pg) for n, f in files.items() for r, pg in f.get("drawn_text_changed_not_by_cut", {}).items() if pg]
    lines += ["", "PDFium or Chromium page text that changed, other than letters reordered on a page where a text array was cut: "
              + ("none." if not off else "; ".join(f"{n} {r} {pg}" for n, r, pg in off))]

    lines += ["", "Every no and cannot tell (tag readers):", ""]
    for name, f in files.items():
        for r in TAG_READERS:
            for rid, (v, why) in f["verdicts"].get(r, {}).items():
                if v in ("no", "cannot tell"):
                    c = f.get("causes", {}).get(r, {}).get(rid)
                    lines.append(f"- {name} {rid} — {r}: {v}" + (f" [{c}]" if c else "") + f": {why}")

    lines += ["", "Before vs after (anything not the same):", ""]
    clean = 0
    for name, f in files.items():
        diffs = []
        for reader, checks in f["before_after"].items():
            for k, v in checks.items():
                if v != "same":
                    diffs.append(f"{reader} {k}: {v}")
        for reader, pages in f["old_tags_changed_on_pages"].items():
            if pages:
                diffs.append(f"{reader} tags already in the file changed on pages {pages}")
        for renderer, p in f["pictures"].items():
            if not p:
                diffs.append(f"{renderer} pictures: not run")
            elif p.get("error"):
                diffs.append(f"{renderer} pictures: {p['error']}")
            elif p["pages_different"]:
                diffs.append(f"{renderer} pictures differ: " + ", ".join(
                    f"p{d['page']} {d['pixels']} px" for d in p["pages_different"]))
        d = f["drawing_commands"]
        if d["different"]:
            diffs.append(f"drawing commands (tag marks left out) different on pages {d['different']}")
        if f["picture_pages_changed"]:
            split = sorted(set(f["picture_pages_changed"]) & set(d["text_arrays_split"]))
            diffs.append(f"drawing commands on the pages drawn differently: "
                         + ("exactly the same" if not split and not set(f["picture_pages_changed"]) & set(d["different"])
                            else f"text arrays cut on {split}, different on "
                                 f"{sorted(set(f['picture_pages_changed']) & set(d['different']))}"))
        diffs += warning_notes(f["warnings"])
        if diffs:
            lines.append(f"- {name}: " + "; ".join(diffs))
        else:
            clean += 1
    lines.append(f"- {clean} of {len(files)} files: everything the same.")
    dc = [f["drawing_commands"] for f in files.values()]
    lines.append(f"- Drawing commands with tag marks left out (pypdf), {sum(d['pages'] for d in dc)} pages: exactly the "
                 f"same on {sum(d['exact'] for d in dc)}; same glyphs and spacing in the same order, with text arrays "
                 f"cut into pieces, on {sum(len(d['text_arrays_split']) for d in dc)}; different on "
                 f"{sum(len(d['different']) for d in dc)}.")

    lines += ["", "Warnings before → after:", "", "| File | qpdf exit | qpdf warnings | veraPDF UA-1 failed rules | "
              "new rules | rules gone | failed checks |", "|---|---|---|---|---|---|---|"]
    for name, f in files.items():
        w = f["warnings"]
        if not w:
            continue
        lines.append(f"| {name} | {w['qpdf_exit'][0]} → {w['qpdf_exit'][1]} | {w['qpdf_warnings'][0]} → "
                     f"{w['qpdf_warnings'][1]} | {w['vera_failed_rules'][0]} → {w['vera_failed_rules'][1]} | "
                     f"{', '.join(w['vera_new_rules']) or '-'} | {', '.join(w['vera_gone_rules']) or '-'} | "
                     f"{w['vera_failed_checks'][0]} → {w['vera_failed_checks'][1]} |")
    return "\n".join(lines) + "\n"
