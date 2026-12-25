"""engine.fix(): write Formula tags with Alt text into a PDF without changing how any page looks."""
from __future__ import annotations

import io
import re

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, NameObject, BooleanObject

from . import added as by_hand
from .drawings import unread_drawings
from .glyphs import read_pages
from .in_place import after_the_question, numbers_before_questions
from .marking import (CannotSplit, PagePlan, artifact_flags, exact_numbers, join_pieces, mark_page, on_two_lines, scan_marked,
                      split_marked, text_blocks)
from .mathml import for_tag
from .structure import SPOKEN, StructEditor

FIX_VERSION = "rules-2"


def fix(pdf_bytes: bytes, readings: list[dict], answers: dict[str, str] | None = None,
        added: list[dict] | None = None) -> tuple[bytes, dict]:
    """readings: from engine.read(). answers: {reading id: words a person confirmed}; these are written even for
    readings the engine could not tell, and replace the engine's words for readings it could.
    added: math a person pointed at because the engine missed it (engine/added.py); reported apart."""
    answers = answers or {}
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter(clone_from=reader)
    writer.pdf_header = reader.pdf_header        # pypdf would write %PDF-1.3 otherwise
    pages = read_pages(pdf_bytes)
    report = {"version": FIX_VERSION, "formulas_written": [], "formulas_skipped": [], "pages_tagged": [],
              "pages_already_tagged": [], "pages_picture_only": [], "pages_not_fixed": [], "pages_with_unread_drawings": [],
              "pages_written_into_tags": [], "struct_tree_created": False, "marked_set": False}

    by_page: dict[int, list[dict]] = {}
    all_by_page: dict[int, list[dict]] = {}
    for r in readings:
        all_by_page.setdefault(r["page"], []).append(r)
        words = answers.get(r["id"]) or (r["speech"] if r["status"] == "ok" else None)
        if not words:
            report["formulas_skipped"].append({"id": r["id"], "why": r.get("why") or "no words"})
            continue
        by_page.setdefault(r["page"], []).append({**r, "alt": words})

    hand = by_hand.join(added, pages, writer, by_page, all_by_page, answers) if added else None
    editor = StructEditor(writer)
    report["struct_tree_created"] = editor.created_tree
    keys = [p.get("/StructParents") for p in writer.pages]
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
            if n in all_by_page:
                _into_tags(writer, page, page_content, by_page.get(n, []), all_by_page[n], editor,
                           keys.count(page.get("/StructParents")) == 1, report, hand)
            continue
        drawings = unread_drawings(page_content, all_by_page.get(n, []))
        if drawings:
            report["pages_with_unread_drawings"].append({"page": n, "drawings": drawings})
        if not page_content.glyphs and not by_page.get(n):      # with no glyphs, only an added drawing has words
            continue
        plan, alts, ids = _plan(page_content, by_page.get(n, []), report)
        if hand:
            by_hand.in_order(page_content, plan, by_page.get(n, []))
        in_forms = [r["id"] for r in by_page.get(n, []) if r["id"] not in ids.values() and _in_form(page_content, r)]
        if in_forms:
            report["pages_not_fixed"].append({"page": n, "formulas": in_forms, "why": FORM_WHY})
        content = ContentStream(page.get_contents(), writer)
        plan.before = numbers_before_questions(page_content, plan.owners, text_blocks(content.operations, page_content))
        after_the_question(page_content, plan)
        plan.words = alts
        new_ops, units = mark_page(list(content.operations), page_content, plan)
        if not units:
            covered_all = False
            continue
        content.operations = new_ops
        # A new stream object for every page: replace_contents would rewrite a stream other pages share.
        page[NameObject("/Contents")] = writer._add_object(content)
        info = editor.add_page(n, page.indirect_reference, units, alts, _mathml(dict(enumerate(by_page.get(n, []))), alts))
        report["pages_tagged"].append({"page": n, **info})
        report["formulas_written"].extend(ids[f] for f in sorted({u.owner[1] for u in units if u.owner[0] == "f"}))

    if hand:
        by_hand.on_drawings(hand, editor)
        by_hand.settle(report, hand)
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


def _mathml(readings: dict[int, dict], words: dict[int, str]) -> dict[int, str]:
    """The MathML each formula's tag gets (engine/mathml.py: for_tag)."""
    made = {f: for_tag(readings[f], said) for f, said in words.items()}
    return {f: text for f, text in made.items() if text}


def _view_box(page, page_content) -> tuple:
    """The part of the page a viewer shows (crop box), used to find where glyphs fall on the pixel grid."""
    try:
        return tuple(float(v) for v in page.cropbox)
    except (KeyError, TypeError, ValueError, AttributeError):
        return page_content.mediabox


def _into_tags(writer, page, page_content, readings: list[dict], every: list[dict], editor: StructEditor,
               own_key: bool, report: dict, hand: dict | None = None) -> None:
    """Write the math words into a page that already has tags, keeping every tag it has. A formula that cannot be
    placed safely is skipped with a plain reason (tag_why); one the file already speaks is left as it is."""
    n = page_content.page
    content = ContentStream(page.get_contents(), writer)
    ops = list(content.operations)
    if hand:
        readings, every = by_hand.fitting(lambda rs, ev: _plan_into_tags(page, page_content, ops, rs, ev, editor, own_key),
                                          readings, every, hand)
    try:                     # nothing is changed until the plan is whole; a tag list this code cannot read is left
        why, active, plan, segments, new_ops = _plan_keeping_the_sure(page, page_content, ops, readings, every,
                                                                      editor, own_key)
    except CANNOT_PLAN:
        why, active, plan, segments, new_ops = {r["id"]: "tags_do_not_match" for r in every}, {}, None, {}, ops
    spoken = {i for i, reason in why.items() if reason == "already_spoken"}
    if active:
        words = {f: r["alt"] for f, r in active.items()}
        owners, lines, _ = _owners(page_content, active)
        new_ops, joined = join_pieces(new_ops, editor.pieces_to_join(plan), words, page_content,
                                      on_two_lines(page_content, owners),
                                      {id(ops[paint]): f for paint, f in lines.values()})
        if joined or any(len(segs) > 1 for segs in segments.values()):
            content.operations = exact_numbers(new_ops)
            page[NameObject("/Contents")] = writer._add_object(content)
        editor.apply_into_tags(page.indirect_reference, plan["parents"], plan, words, _mathml(active, words), joined)
        report["formulas_written"].extend(r["id"] for _, r in sorted(active.items()))
    written = {r["id"] for r in active.values()}
    for r in readings:
        if r["id"] not in written:
            report["formulas_skipped"].append({"id": r["id"], "why": "page_already_tagged", "tag_why": why[r["id"]]})
    for entry in report["formulas_skipped"]:
        if entry["id"] in spoken and "tag_why" not in entry:
            entry["tag_why"] = "already_spoken"
    if readings and not written:
        report["pages_already_tagged"].append(n)
    report["pages_written_into_tags"].append({"page": n, "written": len(written), "already_spoken": len(spoken),
                                              "left": len(every) - len(written) - len(spoken)})


CANNOT_PLAN = (CannotSplit, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError)
PUSHES = "would_push_out_another_piece"
MOST_TRIES = 12        # answers of one page tried one at a time; the rest stay in the web copy


def _plan_keeping_the_sure(page, page_content, ops, readings: list[dict], every: list[dict], editor: StructEditor,
                           own_key: bool):
    """_plan_into_tags, but a piece that only a person's answer lets in never costs a sure piece its place. When it
    would, or when several answers fail together, they are tried one at a time and the ones that push something out are
    left for the web copy."""
    def tried(rs):
        try:
            got = _plan_into_tags(page, page_content, ops, rs, every, editor, own_key)
            return got, {r["id"] for r in got[1].values()}
        except CANNOT_PLAN:
            return None, set()

    answered = [r for r in readings if r["status"] != "ok"]
    if not answered:
        return _plan_into_tags(page, page_content, ops, readings, every, editor, own_key)
    best, keep = tried(readings)
    out = [r["id"] for r in answered if r["id"] not in keep]
    if best and len(out) < 2 and {r["id"] for r in readings if r["status"] == "ok"} <= keep:
        return best
    alone, sure = tried([r for r in readings if r["status"] == "ok"])
    if not best or not sure <= keep:
        best, keep, out = alone, sure, [r["id"] for r in answered]
    first_why = best[0] if best else {}
    for i in out[:MOST_TRIES]:
        got, now = tried([r for r in readings if r["id"] == i or r["id"] not in out])
        if got and keep | {i} <= now:
            best, keep = got, now
            out = [o for o in out if o != i]
    if best is None:
        raise CannotSplit("no plan without the answers either")
    for i in out:
        best[0][i] = best[0].get(i) or first_why.get(i) or PUSHES
    return best


def _plan_into_tags(page, page_content, ops, readings, every, editor: StructEditor, own_key: bool):
    named = _named_props(page)
    marked = scan_marked(ops, _named_mcids(named))
    key = _whole_number(page.get("/StructParents"))
    parents = editor.page_parents(key) if key is not None and own_key else None
    why_page = ("page_has_no_tag_list" if page.get("/StructParents") is None else "tags_do_not_match" if key is None
                else "two_pages_share_a_tag_list" if not own_key else "tags_do_not_match" if parents is None
                else "command_split_across_streams" if _split_across_streams(page, ops) else None)
    flags = artifact_flags(ops)
    marks = [(i, marked.match.get(i, len(ops))) for i, (args, op) in enumerate(ops) if op == b"BDC" and len(args) > 1]
    why = {r["id"]: why_page or _says(r, page_content, marked, ops, parents, editor, named, flags, marks)
           for r in every}
    active = {f: r for f, r in enumerate(readings) if why[r["id"]] is None}
    plan, segments, new_ops = None, {}, ops
    view = _view_box(page, page_content)
    # A new MCID must not be one a tag lists but nothing draws, nor one a drawn group (form) on the page uses.
    used = marked.mcids | editor.mcids_listed(page.indirect_reference) | _form_mcids(page)
    floor = max(len(parents) if parents is not None else 0, max(marked.mcids, default=-1) + 1)
    next_mcid = max(floor, max(used, default=-1) + 1)
    if active and next_mcid > floor + MAX_MCID_GAP:            # the tag list would have to grow by a huge gap
        why.update({r["id"]: "tags_do_not_match" for r in active.values()})
        active = {}
    while active:
        owners, bars, clash = _owners(page_content, active)
        failed = {f: "glyph_in_two_formulas" for f in clash}
        if not failed:
            new_ops, segments, failed = split_marked(ops, page_content, marked, owners, bars, next_mcid, view)
        if not failed:
            plan, failed = editor.plan_into_tags(page.indirect_reference, parents, segments)
        if not failed:
            break
        answered = {f: reason for f, reason in failed.items() if active[f]["status"] != "ok"}
        for f, reason in (answered or failed).items():         # an answer goes before a sure piece does
            why[active.pop(f)["id"]] = reason
    if active:
        plan = {**plan, "parents": parents}
    return why, active, plan, segments, new_ops


def _split_across_streams(page, ops: list) -> bool:
    """A page drawn from several streams where a string, comment, picture or word starts in one stream and ends in
    the next. Viewers read that in different ways, so rewriting it as one stream could change the picture."""
    contents = page.get("/Contents")
    contents = contents.get_object() if contents is not None else None
    if not isinstance(contents, ArrayObject) or len(contents) < 2:
        return False
    datas = [stream.get_object().get_data() for stream in contents]
    for k, data in enumerate(datas[:-1]):
        nxt = next((d for d in datas[k + 1:] if d), b"")
        if not _ends_between_commands(data) or (data and nxt and _regular(data[-1]) and _regular(nxt[0])):
            return True
    return False


DELIMITERS = b"()<>[]{}/%"
WHITE = b" \t\r\n\f\x00"


def _regular(byte: int) -> bool:
    return byte not in DELIMITERS and byte not in WHITE


def _ends_between_commands(data: bytes) -> bool:
    """True when the stream ends outside every string, hex string, comment and inline picture."""
    i, n = 0, len(data)
    while i < n:
        c = data[i]
        if c == 0x25:                                      # % comment, to the end of the line
            while i < n and data[i] not in b"\r\n":
                i += 1
            if i >= n:
                return False
        elif c == 0x28:                                    # ( string ), may nest, \ escapes
            depth = 1
            i += 1
            while i < n and depth:
                if data[i] == 0x5C:
                    i += 1
                elif data[i] == 0x28:
                    depth += 1
                elif data[i] == 0x29:
                    depth -= 1
                i += 1
            if depth:
                return False
            continue
        elif c == 0x3C and data[i + 1:i + 2] != b"<":     # < hex string >
            end = data.find(b">", i)
            if end < 0:
                return False
            i = end
        elif c == 0x3C:
            i += 1
        elif data[i:i + 2] == b"ID" and (i == 0 or not _regular(data[i - 1])) and \
                (i + 2 >= n or not _regular(data[i + 2])):           # inline picture: skip to EI
            k = i + 3
            while True:
                k = data.find(b"EI", k)
                if k < 0:
                    return False
                if not _regular(data[k - 1]) and (k + 2 >= n or not _regular(data[k + 2])):
                    break
                k += 2
            i = k + 2
            continue
        i += 1
    return True


def _whole_number(value) -> int | None:
    value = value.get_object() if hasattr(value, "get_object") else value
    if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) != int(value):
        return None
    return int(value)


def _named_props(page) -> dict[str, DictionaryObject]:
    """The page resources' property lists, by name (/Span /MC1 BDC uses /MC1 from here)."""
    resources = page.get("/Resources")
    resources = resources.get_object() if resources is not None else None
    props = resources.get("/Properties") if isinstance(resources, DictionaryObject) else None
    props = props.get_object() if props is not None else None
    if not isinstance(props, DictionaryObject):
        return {}
    return {str(name): value.get_object() for name, value in props.items()
            if isinstance(value.get_object(), DictionaryObject)}


def _named_mcids(named: dict) -> dict[str, int]:
    out = {}
    for name, value in named.items():
        if "/MCID" in value:
            mcid = _whole_number(value["/MCID"])
            if mcid is None:
                raise CannotSplit("tags_do_not_match")
            out[name] = mcid
    return out


OWN_WORDS = ("/ActualText", "/Alt", "/E")


def _own_words(props, named: dict) -> str:
    """The words a mark says instead of what it draws (ActualText, Alt, E), inline or kept in the resources."""
    if isinstance(props, NameObject):
        props = named.get(str(props))
    if not isinstance(props, DictionaryObject):
        return ""
    return " ".join(str(props.get(k, "") or "") for k in OWN_WORDS).strip()


def _says(r: dict, page_content, marked, ops, parents, editor: StructEditor, named: dict, flags: list,
          marks: list) -> str | None:
    """None when the formula may be written; "already_spoken", or why it is left, otherwise."""
    if _in_form(page_content, r):
        return "inside_form_xobject"
    pieces = {marked.piece_of[page_content.glyphs[g["i"]].op.index] for g in r["glyphs"]}
    at = {page_content.glyphs[g["i"]].op.index for g in r["glyphs"]}
    if any(flags[k] for k in at):                   # inside an Artifact, also when that sits inside a tagged piece
        return "math_marked_as_decoration"
    if -1 in pieces:
        return "math_outside_every_tag"
    found = []
    for p in pieces:
        piece = marked.pieces[p]
        text = _own_words(ops[piece.start][0][1], named)
        for i, end in marks:                        # every other mark around the math, inside or around the piece
            if i != piece.start and any(i < k < end for k in at):
                text = (text + " " + _own_words(ops[i][0][1], named)).strip()
        if text:
            found.append(("spoken" if SPOKEN.search(text) else "words", text))
        elif piece.mcid is not None and piece.mcid < len(parents):
            found.append(editor.said(parents[piece.mcid]))
    kinds = {f[0] for f in found if f is not None}
    if "spoken" in kinds:
        return "already_spoken"
    if "words" in kinds:
        return "tag_has_its_own_words"
    if "formula" in kinds:
        return "already_in_a_formula_tag"
    if "not_known" in kinds:
        return "tag_kind_not_known"
    return None


MAX_MCID_GAP = 1000      # how far past the page's own MCIDs a new one may go
MAX_FORM_DEPTH = 8
FORM_MCID = re.compile(rb"/MCID\s+(\d+)")


def _form_mcids(page) -> set[int]:
    """Every MCID a drawn group (form XObject) on the page marks, read loosely from its bytes: too many only
    pushes the new MCID higher."""
    found: set[int] = set()
    seen: set[int] = set()
    stack = [(page.get("/Resources"), 0)]
    while stack:
        res, depth = stack.pop()
        res = res.get_object() if res is not None else None
        if not isinstance(res, DictionaryObject) or depth > MAX_FORM_DEPTH:
            continue
        xobjects = res.get("/XObject")
        xobjects = xobjects.get_object() if xobjects is not None else None
        for ref in (xobjects.values() if isinstance(xobjects, DictionaryObject) else []):
            if getattr(ref, "idnum", None) in seen:
                continue
            seen.add(getattr(ref, "idnum", None))
            form = ref.get_object()
            if not isinstance(form, DictionaryObject) or form.get("/Subtype") != "/Form":
                continue
            found.update(int(m) for m in FORM_MCID.findall(form.get_data()))
            inner = form.get("/Resources")
            inner = inner.get_object() if inner is not None else None
            props = inner.get("/Properties") if isinstance(inner, DictionaryObject) else None
            props = props.get_object() if props is not None else None
            for prop in (props.values() if isinstance(props, DictionaryObject) else []):
                prop = prop.get_object()
                mcid = _whole_number(prop.get("/MCID")) if isinstance(prop, DictionaryObject) else None
                if mcid is not None:
                    found.add(mcid)
            stack.append((inner, depth + 1))
    return found


def _owners(page_content, active: dict[int, dict]) -> tuple[dict[int, int], dict[int, tuple[int, int]], set[int]]:
    owners: dict[int, int] = {}
    bars: dict[int, tuple[int, int]] = {}
    clash: set[int] = set()
    for f, r in active.items():
        for g in r["glyphs"]:
            if g["i"] in owners and owners[g["i"]] != f:
                clash.update((f, owners[g["i"]]))
            owners[g["i"]] = f
        for ln in (page_content.lines[k] for k in _bar_lines(r["tree"])):
            if ln.op.stream == ():
                bars[ln.start] = (ln.op.index, f)
    return owners, bars, clash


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
    for f, r in sorted(enumerate(readings), key=lambda x: x[1]["status"] != "ok"):    # sure pieces take their marks first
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
    beside = _drawn_beside(page_content)
    for f in sorted(alts):
        host = _host_glyph(page_content, owners, readings[f]["bbox"], f, beside)
        if host is not None:
            after.setdefault(host, []).append(f)
    forms = {path[0] for path in page_content.forms if any(g.op.stream[:1] == path[:1] for g in page_content.glyphs)}
    return PagePlan(owners=owners, bars=bars, form_names_with_text=forms, after=after), alts, ids


HOST_OVERLAP = 0.5     # share of the glyph's height that must sit inside the formula's height
HOST_REACH = 3.0       # em: how far left of the formula the host glyph may end
HOST_SLACK = 0.25      # em: the host may end this far inside the formula's left edge
# A tall bracket or brace drawn from a math font often has a box that stands higher than the formula it opens, so
# it only needs to touch the formula's height ("{" before a system, "(" before a stacked fraction; fh4 job 070).
OPENERS = set("([{\u27e8\u2329")
OPENER_TOUCH = 0.05    # em: ... or end this little above it
# ... but only when the glyph drawn right after it, past spaces, belongs to this same formula, or the glyph drawn
# right before it does, no letter or digit comes right after it, and the bracket is drawn clearly bigger than every
# glyph of the formula (a big bracket drawn after its formula, then ")"). A text "(" on the line above, as in
# "See (note)", "(NOTE)" in small caps or "See (1/2)", is followed by its own words or by another formula, or is no
# bigger than the formula. (Math fonts' big brackets report a short box, so their height cannot tell them apart.)
# Known limit: a big bracket drawn after its formula and then followed by a word or the next formula is not taken;
# every rule tried for that let a text "(" through (fh4 job 070, reviewers 6 to 9).
BIG_BRACKET = 1.2      # a bracket drawn after its formula must be this many times as big as the formula's glyphs


def _drawn_beside(page_content) -> dict[int, tuple[int | None, int | None]]:
    """For each glyph that is not blank: the glyphs drawn just before and just after it, skipping blank ones."""
    drawn = [g.i for g in page_content.glyphs if g.ch and g.ch.strip()]
    return {i: (drawn[k - 1] if k else None, drawn[k + 1] if k + 1 < len(drawn) else None) for k, i in enumerate(drawn)}


def _opens(page_content, owners: dict[int, int], g, f: int, near) -> bool:
    """near: the glyphs drawn just before and just after bracket g. Is it drawn as part of formula f?"""
    if near is None:
        return False
    before, after = near
    if after is not None and owners.get(after) == f:
        return True
    return (before is not None and owners.get(before) == f
            and (after is None or not page_content.glyphs[after].ch.isalnum())
            and _bigger_than(page_content, owners, g, f))


def _bigger_than(page_content, owners: dict[int, int], g, f: int) -> bool:
    """Is bracket g drawn clearly bigger than every glyph of formula f?"""
    sizes = [x.size for x in page_content.glyphs if owners.get(x.i) == f]
    return bool(sizes) and g.size >= BIG_BRACKET * max(sizes)


def _host_glyph(page_content, owners: dict[int, int], bbox, f: int, beside: dict) -> int | None:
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
        em = max(g.size, 1.0)
        opens_math = g.ch in OPENERS and _opens(page_content, owners, g, f, beside.get(g.i)) and overlap >= -OPENER_TOUCH * em
        if overlap < HOST_OVERLAP * height and not opens_math:
            continue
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
