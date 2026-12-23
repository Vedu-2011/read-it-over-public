"""PDFium (Google's PDF library, the one inside Chrome) reads each PDF through its own C API (pypdfium2 bindings):
page text, the text under every marked-content id, the tag tree with Alt text, title, language, bookmarks,
page labels and links. Nothing of ours reads the file; this file only calls PDFium and writes what it says.

    python outside_readers/pdfium_read.py out.json a.pdf [b.pdf ...]
"""
from __future__ import annotations

import ctypes
import json
import sys
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw

MAX_DEPTH = 200


def _wide(fn, *args) -> str:
    n = fn(*args, None, 0)
    if n <= 2:
        return ""
    buf = ctypes.create_string_buffer(n)
    kind = (getattr(fn, "argtypes", None) or [None, ctypes.c_void_p])[-2]
    fn(*args, ctypes.cast(buf, kind) if kind is not None else buf, n)
    return buf.raw[: n - 2].decode("utf-16-le", errors="replace")


def _mcid_text(page, textpage, boxes: dict[int, list] | None = None) -> dict[int, str]:
    """Text under every marked-content id; also fills boxes[mcid] with PDFium's [left, bottom, right, top] of each
    text piece under it, in drawing order."""
    out: dict[int, str] = {}
    boxes = {} if boxes is None else boxes

    def visit(obj, depth=0):
        kind = raw.FPDFPageObj_GetType(obj)
        if kind == raw.FPDF_PAGEOBJ_FORM and depth < 20:
            for i in range(raw.FPDFFormObj_CountObjects(obj)):
                visit(raw.FPDFFormObj_GetObject(obj, i), depth + 1)
            return
        if kind != raw.FPDF_PAGEOBJ_TEXT:
            return
        mcid = raw.FPDFPageObj_GetMarkedContentID(obj)
        if mcid < 0:
            return
        text = _wide(raw.FPDFTextObj_GetText, obj, textpage.raw)
        out[mcid] = out.get(mcid, "") + text
        if text.strip():
            l, b, r, t = (ctypes.c_float() for _ in range(4))
            if raw.FPDFPageObj_GetBounds(obj, ctypes.byref(l), ctypes.byref(b), ctypes.byref(r), ctypes.byref(t)):
                boxes.setdefault(mcid, []).append(
                    [round(l.value, 2), round(b.value, 2), round(r.value, 2), round(t.value, 2)])

    for i in range(raw.FPDFPage_CountObjects(page.raw)):
        visit(raw.FPDFPage_GetObject(page.raw, i))
    return out


def _struct_seq(page, texts: dict[int, str]) -> list[dict]:
    tree = raw.FPDF_StructTree_GetForPage(page.raw)
    if not tree:
        return []
    seq: list[dict] = []

    def mcids_under(elem, depth) -> list[int]:
        found = []
        for i in range(raw.FPDF_StructElement_CountChildren(elem)):
            kid = raw.FPDF_StructElement_GetChildAtIndex(elem, i)
            if kid:
                if depth < MAX_DEPTH:
                    found += mcids_under(kid, depth + 1)
            else:
                m = raw.FPDF_StructElement_GetChildMarkedContentID(elem, i)
                if m >= 0:
                    found.append(m)
        return found

    def walk(elem, depth):
        if depth > MAX_DEPTH:
            return
        alt = _wide(raw.FPDF_StructElement_GetAltText, elem)
        role = _wide(raw.FPDF_StructElement_GetType, elem)
        if alt:
            inner = mcids_under(elem, depth)
            seq.append({"kind": "alt", "role": role, "alt": alt, "mcids": inner,
                        "inner": "".join(texts.get(m, "") for m in inner)})
            return
        for i in range(raw.FPDF_StructElement_CountChildren(elem)):
            kid = raw.FPDF_StructElement_GetChildAtIndex(elem, i)
            if kid:
                walk(kid, depth + 1)
            else:
                m = raw.FPDF_StructElement_GetChildMarkedContentID(elem, i)
                if m >= 0:
                    seq.append({"kind": "text", "mcid": m, "text": texts.get(m, "")})

    try:
        for i in range(raw.FPDF_StructTree_CountChildren(tree)):
            el = raw.FPDF_StructTree_GetChildAtIndex(tree, i)
            if el:
                walk(el, 0)
    finally:
        raw.FPDF_StructTree_Close(tree)
    return seq


def _links(page) -> list[str]:
    out = []
    pos = ctypes.c_int(0)
    link = raw.FPDF_LINK()
    while raw.FPDFLink_Enumerate(page.raw, ctypes.byref(pos), ctypes.byref(link)):
        action = raw.FPDFLink_GetAction(link)
        if action:
            n = raw.FPDFAction_GetURIPath(page.pdf.raw, action, None, 0)
            if n > 1:
                buf = ctypes.create_string_buffer(n)
                raw.FPDFAction_GetURIPath(page.pdf.raw, action, buf, n)
                out.append(buf.value.decode("latin-1"))
                continue
        dest = raw.FPDFLink_GetDest(page.pdf.raw, link)
        out.append(f"dest:page{raw.FPDFDest_GetDestPageIndex(page.pdf.raw, dest)}" if dest else "other")
    return out


def read_file(path: str) -> dict:
    pdf = pdfium.PdfDocument(path)
    try:
        meta = pdf.get_metadata_dict()
        labels = []
        for i in range(len(pdf)):
            labels.append(_wide(raw.FPDF_GetPageLabel, pdf.raw, i))
        lang = _wide(raw.FPDFCatalog_GetLanguage, pdf.raw) if hasattr(raw, "FPDFCatalog_GetLanguage") else None
        toc = []
        for b in pdf.get_toc():
            dest = b.get_dest()
            toc.append([b.level, b.get_title(), dest.get_index() if dest else None])
        pages = []
        for i in range(len(pdf)):
            page = pdf[i]
            textpage = page.get_textpage()
            stream = textpage.get_text_range()
            boxes: dict[int, list] = {}
            texts = _mcid_text(page, textpage, boxes)
            seq = _struct_seq(page, texts)
            pages.append({"page": i + 1, "stream": [stream], "seq": seq, "tagged": bool(seq), "links": _links(page),
                          "mcid_text": {str(k): v for k, v in texts.items()},
                          "mcid_boxes": {str(k): v for k, v in boxes.items()}})
            textpage.close()
            page.close()
        return {"meta": {"numPages": len(pdf), "title": meta.get("Title") or None, "lang": lang or None,
                         "outline": toc, "labels": labels}, "pages": pages, "error": None}
    finally:
        pdf.close()


def main() -> int:
    out, files = sys.argv[1], sys.argv[2:]
    result = {"reader": f"PDFium {pdfium.PDFIUM_INFO} (pypdfium2 {pdfium.PYPDFIUM_INFO})", "files": {}}
    for f in files:
        try:
            result["files"][Path(f).name] = read_file(f)
        except Exception as e:   # one odd file must not stop the others; say what happened
            result["files"][Path(f).name] = {"pages": [], "meta": None, "error": f"{type(e).__name__}: {e}"[:300]}
    Path(out).write_text(json.dumps(result, ensure_ascii=False))
    print(f"{result['reader']}: {len(files)} files -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
