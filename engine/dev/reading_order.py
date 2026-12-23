"""Dev-only: print a page's reading order from its tag tree, so before/after can be compared.

usage: python -m engine.dev.reading_order file.pdf --page 9 [--json out.json]

How it reads the order: it walks the structure tree depth first (the order PDF/UA says assistive tech should
follow) and, for every marked-content id on the page, prints the text our glyph reader finds under that id.
A Formula element prints its Alt text (what a screen reader that honours Alt would say) next to the raw glyphs.
If the page has no tags, it prints the text in content-stream order instead, which is roughly what a reader
falls back to. This is a program reading the file, NOT a test with a screen reader or a screen reader user.
"""
from __future__ import annotations

import argparse
import io
import json
import sys

from pypdf import PdfReader

from engine.glyphs import read_pages

MAX_DEPTH = 80
LINE_JUMP = 0.5   # em: a baseline move bigger than this starts a new line in the untagged fallback


def _kids(obj) -> list:
    k = obj.get("/K")
    if k is None:
        return []
    return list(k) if isinstance(k, list) else [k]


def _mcid_text(glyphs) -> dict[int, str]:
    out: dict[int, list[str]] = {}
    for g in glyphs:
        if g.mcid is not None:
            out.setdefault(g.mcid, []).append(g.ch or "\ufffd")
    return {m: "".join(chs) for m, chs in out.items()}


def tagged_order(reader: PdfReader, page_number: int, glyphs) -> list[dict]:
    """Depth-first walk in true kid order. Returns items {depth, role, alt?, text}: one item per run of an
    element's own text between its child elements, so a Formula between two text pieces prints between them."""
    page_id = reader.pages[page_number - 1].indirect_reference.idnum
    texts = _mcid_text(glyphs)
    items: list[dict] = []

    def page_of(obj, inherited):
        pg = obj.raw_get("/Pg") if "/Pg" in obj else None
        return getattr(pg, "idnum", inherited)

    def walk(node, depth, inherited_pg) -> bool:
        obj = node.get_object()
        if depth > MAX_DEPTH or not hasattr(obj, "get"):
            return False
        pg = page_of(obj, inherited_pg)
        role = str(obj.get("/S", ""))[1:]
        alt = str(obj["/Alt"]) if "/Alt" in obj else None
        start = len(items)
        run: list[str] = []

        def flush():
            text = " ".join(t.strip() for t in run if t.strip())
            if text:
                items.append({"depth": depth, "role": role, "text": text, **({"alt": alt} if alt else {})})
            run.clear()

        for kid in _kids(obj):
            mcid = None
            if isinstance(kid, int):
                mcid = kid if pg == page_id else None
            else:
                kobj = kid.get_object()
                if kobj.get("/Type") == "/MCR":
                    mcid = int(kobj["/MCID"]) if page_of(kobj, pg) == page_id else None
                elif kobj.get("/Type") != "/OBJR":
                    flush()
                    walk(kid, depth + 1, pg)
                    continue
            if mcid is not None and mcid in texts:
                run.append(texts[mcid])
        flush()
        if alt and len(items) > start and "alt" not in items[start]:
            items.insert(start, {"depth": depth, "role": role, "text": "", "alt": alt})
        return len(items) > start

    root = reader.trailer["/Root"].get("/StructTreeRoot")
    if root is not None:
        walk(root, 0, None)
    return items


def stream_order(glyphs) -> list[str]:
    """Untagged fallback: glyph text in content-stream order, broken into lines when the baseline jumps."""
    lines: list[str] = []
    current: list[str] = []
    last = None
    for g in glyphs:
        y = g.origin[1]
        if last is not None and abs(y - last[0]) > LINE_JUMP * max(last[1], 1):
            lines.append("".join(current).strip())
            current = []
        current.append(g.ch or "\ufffd")
        last = (y, g.size)
    if current:
        lines.append("".join(current).strip())
    return [s for s in lines if s]


def heard(items: list[dict]) -> list[str]:
    """What a reader that follows the tags and uses Alt would get, one entry per element."""
    out = []
    for it in items:
        if "alt" in it:
            out.append(f"[math] {it['alt']}")
        elif it["text"]:
            out.append(it["text"])
    return out


def reading_order(pdf_bytes: bytes, page_number: int) -> dict:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    page = reader.pages[page_number - 1]
    glyphs = read_pages(pdf_bytes, pages=[page_number])[0].glyphs
    tagged = "/StructParents" in page and reader.trailer["/Root"].get("/StructTreeRoot") is not None
    result = {"page": page_number, "page_is_tagged": tagged,
              "method": "pypdf structure-tree walk + engine.glyphs text per MCID (not a screen reader)"}
    if tagged:
        items = tagged_order(reader, page_number, glyphs)
        result["tag_tree"] = items
        result["reading_order"] = heard(items)
    else:
        result["reading_order_untagged_content_stream"] = stream_order(glyphs)
    return result


def _print(r: dict) -> None:
    print(f"page {r['page']} — tagged: {r['page_is_tagged']} — {r['method']}")
    if r["page_is_tagged"]:
        for it in r["tag_tree"]:
            alt = f"  Alt=\"{it['alt']}\"" if "alt" in it else ""
            print(f"{'  ' * it['depth']}{it['role']}{alt}: {it['text']}")
    else:
        print("no tags on this page; text in content-stream order:")
        for line in r["reading_order_untagged_content_stream"]:
            print("  " + line)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf")
    ap.add_argument("--page", type=int, required=True)
    ap.add_argument("--json")
    args = ap.parse_args()
    try:
        r = reading_order(open(args.pdf, "rb").read(), args.page)
    except (OSError, IndexError) as e:
        print(f"could not read {args.pdf} page {args.page}: {e}", file=sys.stderr)
        return 1
    _print(r)
    if args.json:
        with open(args.json, "w") as f:
            json.dump(r, f, indent=2, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
