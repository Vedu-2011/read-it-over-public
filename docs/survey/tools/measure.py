"""Count tags in one PDF with pypdf. Prints JSON.

  measure.py FILE            counts only
  measure.py FILE --alts     also lists the words found on tags (never allowed with --sealed)
  measure.py FILE --sealed   numbers only, for the sealed files named in METHOD.md
Text on pages is never decoded; the script only checks whether a page shows any.
"""
import json, re, sys
from collections import Counter
from pypdf import PdfReader
from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, IndirectObject, NameObject, StreamObject

sys.setrecursionlimit(20000)
FILEISH = re.compile(r"^\S*\.(png|jpe?g|gif|eps|wmf|emf|tiff?|ai|svg|pdf|bmp|indd)$", re.I)
STANDIN = {"image", "picture", "equation", "formula", "figure", "graphic", "math", "photo", "object", "untitled", "null"}


def text(v):
    """The string as stored. pypdf sometimes reads plain letters as pairs (UTF-16); undo that."""
    s = "" if v is None else str(v)
    if s and sum(ord(c) >= 0x3000 for c in s) > len(s) / 2:
        b = b"".join(c.encode("utf-16le", "surrogatepass") if ord(c) > 255 else bytes([ord(c)]) for c in s)
        if sum(32 <= x < 127 or x in (9, 10, 13) for x in b) > 0.9 * len(b):
            return b.decode("latin-1")
    return s


def words(v):
    if v is None:
        return False
    t = text(v).replace("\x00", "").strip()
    return bool(re.search(r"[^\W_]", t)) and not FILEISH.match(t) and t.lower().strip(". 0123456789") not in STANDIN \
        if not t.isdigit() else bool(t)


def ob(x):
    try:
        return x.get_object() if isinstance(x, IndirectObject) else x
    except Exception:
        return None


def is_mathml_file(fs):
    fs = ob(fs)
    if not isinstance(fs, DictionaryObject):
        return False
    name = str(ob(fs.get("/UF")) or ob(fs.get("/F")) or "").lower()
    ef = ob(fs.get("/EF")) or {}
    sub = ""
    for k in ("/F", "/UF"):
        s = ob(ef.get(k)) if isinstance(ef, DictionaryObject) else None
        if isinstance(s, DictionaryObject):
            sub += str(s.get("/Subtype", "")).lower()
    return "mathml" in sub.replace("#2b", "+") or name.endswith((".mml", ".mathml"))


def tree(root, out, show):
    rolemap = ob(root.get("/RoleMap")) or {}

    def role(s):
        seen = set()
        while s in rolemap and s not in seen and s not in ("/Formula", "/Figure"):
            seen.add(s); s = str(ob(rolemap[s]))
        return s
    kids = ob(root.get("/K"))
    stack = [(k, None, False) for k in (kids if isinstance(kids, ArrayObject) else [root.raw_get("/K")] if "/K" in root else [])]
    seen = set()
    while stack:
        x, page, in_formula = stack.pop()
        if isinstance(x, IndirectObject):
            if x.idnum in seen:
                continue
            seen.add(x.idnum)
        e = ob(x)
        if isinstance(e, ArrayObject):
            stack += [(k, page, in_formula) for k in e]; continue
        if not isinstance(e, DictionaryObject) or "/S" not in e:
            continue
        out["structure_tags"] += 1
        s0 = str(ob(e["/S"])); s = role(s0)
        ns = ob(e.get("/NS")); ns = str(ob(ns.get("/NS")) or "") if isinstance(ns, DictionaryObject) else ""
        pg = e.raw_get("/Pg") if "/Pg" in e else page
        alt, act = ob(e.get("/Alt")), ob(e.get("/ActualText"))
        ok = words(alt) or words(act)
        formula = s == "/Formula" or "MathML" in ns and s0 == "/math"
        if "MathML" in ns or s0 == "/math":
            out["mathml_tags"] += 1
        af = ob(e.get("/AF"))
        for f in (af if isinstance(af, ArrayObject) else [af] if af is not None else []):
            out["mathml_files"] += is_mathml_file(f)
        if formula:
            out["formula_tags"] += 1
            out["formula_with_alt"] += words(alt)
            out["formula_with_actualtext"] += words(act)
            out["formula_with_words"] += ok
            out["formula_empty_or_standin"] += (alt is not None or act is not None) and not ok
        elif s == "/Figure":
            out["figure_tags"] += 1
            out["figures_with_alt"] += ok
        elif ok:
            out["other_tags_with_words"] += 1
        if ok and show is not None:
            show.append([s0, out["_pages"].get(getattr(pg, "idnum", None)), text(alt)[:300], text(act)[:300]])
        k = e.raw_get("/K") if "/K" in e else None
        if k is not None:
            stack.append((k, pg, in_formula or formula))


def scan(stream, res, reader, out, show, pno, depth, cache, formula=False):
    """True if this content (or a form it uses) shows text. Also counts Alt/ActualText on marked text."""
    shows, draws = False, False
    props = ob((res or {}).get("/Properties")) or {}
    xo = ob((res or {}).get("/XObject")) or {}
    for args, op in ContentStream(stream, reader).operations:
        if op in (b"Tj", b"'", b'"', b"TJ"):
            for a in args:
                for y in (a if isinstance(a, list) else [a]):
                    if isinstance(y, (str, bytes)) and len(y) and not isinstance(y, NameObject):
                        shows = True
        elif op in (b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"S", b"s", b"sh", b"INLINE IMAGE"):
            draws = True
            out["images_on_pages"] += op == b"INLINE IMAGE"
        elif op == b"BDC" and len(args) > 1:
            d = args[1] if isinstance(args[1], DictionaryObject) else ob(props.get(args[1])) if isinstance(args[1], NameObject) else None
            if isinstance(d, DictionaryObject):
                al, ac = ob(d.get("/Alt")), ob(d.get("/ActualText"))
                if words(al) or words(ac):
                    out["marked_text_with_words"] += 1
                    if show is not None:
                        show.append(["marked " + str(args[0]), pno, text(al)[:300], text(ac)[:300]])
        elif op == b"Do" and args and depth < 12:
            f = ob(xo.get(args[0]))
            if isinstance(f, StreamObject):
                if f.get("/Subtype") == "/Form":
                    key = getattr(xo.raw_get(args[0]), "idnum", id(f))
                    if key not in cache:
                        cache[key] = (False, False)
                        cache[key] = scan(f, ob(f.get("/Resources")) or res, reader, out, show, pno, depth + 1, cache)
                    shows |= cache[key][0]; draws |= cache[key][1]
                else:
                    draws = True
                    out["images_on_pages"] += 1
    return shows, draws


def measure(path, alts=False):
    r = PdfReader(path, strict=False)
    out = Counter(); show = [] if alts else None
    res = {"encrypted": r.is_encrypted}
    if r.is_encrypted and not r.decrypt(""):
        res["error"] = "needs a password"; return res
    cat = r.trailer["/Root"].get_object()
    pages = list(r.pages)
    out["_pages"] = {p.indirect_reference.idnum: i + 1 for i, p in enumerate(pages) if p.indirect_reference}
    mark = ob(cat.get("/MarkInfo")) or {}
    root = ob(cat.get("/StructTreeRoot"))
    if isinstance(root, DictionaryObject):
        tree(root, out, show)
        af = ob(root.get("/AF")) or []
        out["mathml_files"] += sum(is_mathml_file(f) for f in af)
    for f in ob(cat.get("/AF")) or []:
        out["mathml_files"] += is_mathml_file(f)
    names = ob((ob(cat.get("/Names")) or {}).get("/EmbeddedFiles"))
    stack = [names] if names else []
    while stack:
        n = ob(stack.pop())
        if isinstance(n, DictionaryObject):
            stack += list(ob(n.get("/Kids")) or [])
            out["mathml_files"] += sum(is_mathml_file(f) for f in (ob(n.get("/Names")) or [])[1::2])
    none, blank, bad = [], [], 0
    cache = {}
    for i, p in enumerate(pages, 1):
        try:
            c = p.get_contents()
            t, d = scan(c, ob(p.get("/Resources")), r, out, show, i, 0, cache) if c is not None else (False, False)
        except Exception as e:
            bad += 1; res["page_error"] = type(e).__name__; continue
        if not t:
            none.append(i)
            if not d:
                blank.append(i)
    info = r.metadata or {}
    res.update(pages=len(pages), tagged=out["structure_tags"] > 0, marked=bool(ob(mark.get("/Marked", False))))
    for k in ("structure_tags", "formula_tags", "formula_with_words", "formula_with_alt", "formula_with_actualtext",
              "formula_empty_or_standin", "figure_tags", "figures_with_alt", "other_tags_with_words",
              "marked_text_with_words", "mathml_tags", "mathml_files", "images_on_pages"):
        res[k] = int(out[k])
    res.update(pages_no_text=len(none), pages_blank=len(blank), pages_unreadable=bad,
               producer=str(ob(info.get("/Producer")) or "")[:120], creator=str(ob(info.get("/Creator")) or "")[:120],
               pdf_created=str(ob(info.get("/CreationDate")) or "")[2:10])
    if alts:
        res["alts"] = show
    return res


if __name__ == "__main__":
    if "--sealed" in sys.argv and "--alts" in sys.argv:
        sys.exit("sealed files: numbers only")
    print(json.dumps(measure(sys.argv[1], "--alts" in sys.argv), ensure_ascii=False, indent=None))
