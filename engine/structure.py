"""Edit the PDF's tag tree (structure tree): add a page's paragraphs and Formula elements with Alt text."""
from __future__ import annotations

import re

from pypdf import PdfWriter
from pypdf.generic import (ArrayObject, DictionaryObject, IndirectObject, NameObject, NullObject, NumberObject,
                           StreamObject, TextStringObject)

from .marking import WORDS, Joined, Segment, Unit

MAX_SEARCH = 4000   # struct elements visited when looking for where a page belongs
MAX_UP = 64         # parents followed from an element up to the root
MATHML_NAME = "formula.mml"   # never a name from the file
MAX_LIFTS = 16      # tags a formula may be gathered up through
# Tags whose place in a table, list, contents or ruby is fixed: one is never moved under a Formula (a TD under a
# Formula is no longer a cell of its row), and a Formula is never put straight into one that may hold only set kinds.
FIXED_PARTS = {"/Table", "/TR", "/TH", "/TD", "/THead", "/TBody", "/TFoot", "/L", "/LI", "/Lbl", "/LBody", "/TOC",
               "/TOCI", "/Caption", "/Ruby", "/RB", "/RT", "/RP", "/Warichu", "/WT", "/WP"}
HOLD_SET_KINDS = {"/Table", "/TR", "/THead", "/TBody", "/TFoot", "/L", "/LI", "/TOC", "/TOCI", "/Ruby", "/RB", "/RT",
                  "/RP", "/Warichu", "/WT", "/WP"}
NOT_KNOWN = "/NS?"   # a PDF 2.0 tag in its own namespace: its kind is not read here, so it is never moved or filled
# Words a person would say for math. A tag's Alt or ActualText with one of them already speaks the math.
SPOKEN = re.compile(r"\b(over|plus|minus|times|equals?|divided|squared|cubed|power|root|percent|fraction|"
                    r"less than|greater than|negative|half|halves|thirds?|fourths?|fifths?|sixths?|"
                    r"sevenths?|eighths?|ninths?|tenths?)\b", re.I)


class StructEditor:
    def __init__(self, writer: PdfWriter):
        self.w = writer
        self.catalog = writer._root_object
        self.created_tree = False
        self._attached: dict[str, IndirectObject] = {}      # MathML -> its file in the PDF, written once
        root = self.catalog.get("/StructTreeRoot")
        if root is None:
            root = self._add(DictionaryObject({
                NameObject("/Type"): NameObject("/StructTreeRoot"),
                NameObject("/ParentTree"): self._add(DictionaryObject({NameObject("/Nums"): ArrayObject()})),
                NameObject("/ParentTreeNextKey"): NumberObject(0),
            }))
            self.catalog[NameObject("/StructTreeRoot")] = root
            self.created_tree = True
        if not isinstance(root, IndirectObject):     # the spec wants it indirect; make it so, keep one copy
            root = self._add(root)
            self.catalog[NameObject("/StructTreeRoot")] = root
        self.root_ref = root
        self.root = self.root_ref.get_object()
        self._ensure_parent_tree()
        self.container_ref = self._container()
        self.page_numbers = {p.indirect_reference.idnum: n for n, p in enumerate(writer.pages, start=1)}

    # ------------------------------------------------------------------ helpers
    def _add(self, obj) -> IndirectObject:
        return self.w._add_object(obj)

    def _ensure_parent_tree(self) -> None:
        """Some files have a bare StructTreeRoot: no ParentTree, or one with neither /Nums nor /Kids."""
        tree = self.root.get("/ParentTree")
        if tree is None:
            self.root[NameObject("/ParentTree")] = self._add(DictionaryObject({NameObject("/Nums"): ArrayObject()}))
            return
        tree = tree.get_object()
        if "/Nums" not in tree and "/Kids" not in tree:
            tree[NameObject("/Nums")] = ArrayObject()

    def _container(self) -> IndirectObject:
        """The element new page sections go into: the single Document element if there is one, else the root."""
        k = self.root.get("/K")
        if k is not None:
            elem = k.get_object()
            if isinstance(elem, DictionaryObject) and elem.get("/S") == "/Document":
                if isinstance(k, IndirectObject):
                    return k
        if self.created_tree:
            doc = self._add(DictionaryObject({
                NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject("/Document"),
                NameObject("/P"): self.root_ref, NameObject("/K"): ArrayObject()}))
            self.root[NameObject("/K")] = doc
            return doc
        return self.root_ref

    def _kids(self, elem: DictionaryObject) -> ArrayObject:
        k = elem.get("/K")
        if isinstance(k, IndirectObject) and isinstance(k.get_object(), ArrayObject):
            return k.get_object()                  # /K 12 0 R pointing at an array: add to that array
        if k is None:
            arr = ArrayObject()
        elif isinstance(k, ArrayObject):
            return k
        else:
            arr = ArrayObject([k])
        elem[NameObject("/K")] = arr
        return arr

    def _first_page(self, node, budget: list[int]) -> int | None:
        """Lowest page number any part of an element is on (None if it has no page)."""
        if budget[0] <= 0:
            return None
        budget[0] -= 1
        obj = node.get_object() if isinstance(node, IndirectObject) else node
        if not isinstance(obj, DictionaryObject):
            return None
        best = None
        pg = obj.get("/Pg")
        if isinstance(pg, IndirectObject):
            best = self.page_numbers.get(pg.idnum)
        k = obj.get("/K")
        if isinstance(k, IndirectObject) and isinstance(k.get_object(), ArrayObject):
            k = k.get_object()
        kids = k if isinstance(k, ArrayObject) else ([k] if k is not None else [])
        for kid in kids:
            p = self._first_page(kid, budget)
            if p is not None and (best is None or p < best):
                best = p
        return best

    # ------------------------------------------------------------------ main
    def add_page(self, page_number: int, page_ref: IndirectObject, units: list[Unit],
                 formula_alts: dict[int, str], mathml: dict[int, str] | None = None) -> dict:
        """Make a Div for the page with one P per text block. A Formula goes right after its host text (the words
        just left of it on the same line), even when it is drawn later; with no host, into the P where its first
        piece is drawn."""
        container = self.container_ref.get_object()
        div_ref = self._add(DictionaryObject({
            NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject("/Div"),
            NameObject("/P"): self.container_ref, NameObject("/Pg"): page_ref, NameObject("/K"): ArrayObject()}))
        div = div_ref.get_object()
        hosted = {f for unit in units for f in unit.then}
        formulas = {f: self._new_elem("/Formula", None, page_ref, alt=formula_alts[f], mathml=(mathml or {}).get(f))
                    for f in sorted({u.owner[1] for u in units if u.owner[0] == "f"})}
        attached: set[int] = set()
        paragraphs: dict[tuple, IndirectObject] = {}
        mcid_owner: dict[int, IndirectObject] = {}

        def paragraph(key) -> IndirectObject:
            if key not in paragraphs:
                paragraphs[key] = self._new_elem("/P", div_ref, page_ref)
                div["/K"].append(paragraphs[key])
            return paragraphs[key]

        def attach(f: int, p_ref: IndirectObject) -> None:
            if f in attached or f not in formulas:
                return
            formulas[f].get_object()[NameObject("/P")] = p_ref
            p_ref.get_object()["/K"].append(formulas[f])
            attached.add(f)

        numbers: dict[int, IndirectObject] = {}
        for unit in units:                      # a question number drawn out of place: its own P, placed below
            if unit.owner[0] == "n":
                if unit.owner[1] not in numbers:
                    numbers[unit.owner[1]] = self._new_elem("/P", div_ref, page_ref)
                numbers[unit.owner[1]].get_object()["/K"].append(NumberObject(unit.mcid))
                mcid_owner[unit.mcid] = numbers[unit.owner[1]]
        for unit in units:
            kind = unit.owner[0]
            if kind == "n":
                continue
            key = unit.owner if kind == "x" else ("t", unit.block)
            if kind == "f":
                f = unit.owner[1]
                if f not in hosted and f not in attached:
                    attach(f, paragraph(key))
                formulas[f].get_object()["/K"].append(NumberObject(unit.mcid))
                mcid_owner[unit.mcid] = formulas[f]
                continue
            for letter in unit.glyphs:
                if letter in numbers:
                    here = div["/K"].index(paragraphs[key]) if key in paragraphs else len(div["/K"])
                    div["/K"].insert(here, numbers.pop(letter))      # a blank before the question may have opened its P
            p_ref = paragraph(key)
            p_ref.get_object()["/K"].append(NumberObject(unit.mcid))
            mcid_owner[unit.mcid] = p_ref
            for f in unit.then:
                attach(f, p_ref)
        for ref in numbers.values():            # never lost, whatever happened to its question
            div["/K"].append(ref)
        for f in formulas:                      # host text never drawn: fall back to the end of the page
            if f not in attached:
                attach(f, paragraph(("late", f)))
        key = self._register_parents(page_ref, mcid_owner)
        kids = self._kids(container)
        kids.insert(self._insert_at(kids, page_number), div_ref)
        return {"struct_parents": key, "paragraphs": len(paragraphs), "formulas": len(formulas),
                "formulas_after_host_text": len(hosted & attached), "mcids": len(mcid_owner)}

    def _new_elem(self, role: str, parent: IndirectObject | None, page_ref: IndirectObject, alt: str | None = None,
                  mathml: str | None = None):
        d = DictionaryObject({
            NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject(role),
            NameObject("/Pg"): page_ref, NameObject("/K"): ArrayObject()})
        if parent is not None:
            d[NameObject("/P")] = parent
        if alt is not None:
            d[NameObject("/Alt")] = TextStringObject(alt)
        if mathml:
            self.attach_mathml(d, mathml)
        return self._add(d)

    def attach_mathml(self, tag: DictionaryObject, mathml: str) -> None:
        """Associate MathML with a tag (ISO 32000-2, 14.13), the way Firefox's pdf.js reads it. Without it pdf.js drops
        the words of a Formula that is one marked piece. A file the tag already has is kept."""
        if mathml not in self._attached:
            data = mathml.encode("utf-8")
            stream = StreamObject()
            stream.set_data(data)
            stream[NameObject("/Type")] = NameObject("/EmbeddedFile")
            stream[NameObject("/Subtype")] = NameObject("/application/mathml+xml")
            stream[NameObject("/Params")] = DictionaryObject({NameObject("/Size"): NumberObject(len(data))})
            ref = self._add(stream)
            self._attached[mathml] = self._add(DictionaryObject({
                NameObject("/Type"): NameObject("/Filespec"), NameObject("/F"): TextStringObject(MATHML_NAME),
                NameObject("/UF"): TextStringObject(MATHML_NAME), NameObject("/AFRelationship"): NameObject("/Supplement"),
                NameObject("/Desc"): TextStringObject("The math of this formula, as MathML"),
                NameObject("/EF"): DictionaryObject({NameObject("/F"): ref, NameObject("/UF"): ref})}))
        had = tag.get("/AF")
        had = had.get_object() if had is not None else None
        kept = list(had) if isinstance(had, ArrayObject) else [tag.raw_get("/AF")] if isinstance(had, DictionaryObject) else []
        tag[NameObject("/AF")] = ArrayObject([self._attached[mathml]] + kept)

    def _register_parents(self, page_ref: IndirectObject, mcid_owner: dict[int, IndirectObject]) -> int:
        tree = self.root["/ParentTree"].get_object()
        nums = tree.get("/Nums")
        used = _parent_keys(tree)
        # A new key above every key in use keeps a Kids-based tree sorted when the leaf goes at the end,
        # and keeps ParentTreeNextKey greater than every key, as the spec asks.
        key = max(int(self.root.get("/ParentTreeNextKey", 0)), max(used, default=-1) + 1)
        arr = ArrayObject([mcid_owner[m] for m in range(len(mcid_owner))])
        arr_ref = self._add(arr)
        if nums is not None:
            nums = nums.get_object()
            pos = 0
            while pos < len(nums) and int(nums[pos]) < key:
                pos += 2
            nums.insert(pos, arr_ref)
            nums.insert(pos, NumberObject(key))
        else:
            leaf = self._add(DictionaryObject({
                NameObject("/Limits"): ArrayObject([NumberObject(key), NumberObject(key)]),
                NameObject("/Nums"): ArrayObject([NumberObject(key), arr_ref])}))
            tree["/Kids"].get_object().append(leaf)
        self.root[NameObject("/ParentTreeNextKey")] = NumberObject(key + 1)
        page_ref.get_object()[NameObject("/StructParents")] = NumberObject(key)
        return key

    def _insert_at(self, kids: ArrayObject, page_number: int) -> int:
        budget = [MAX_SEARCH]
        for n, kid in enumerate(kids):
            p = self._first_page(kid, budget)
            if p is not None and p > page_number:
                return n
        return len(kids)


    # ------------------------------------------------------------------ pages that already have tags
    def page_parents(self, key: int):
        """The ParentTree array of one page (MCID -> element), or None."""
        value = _number_tree_get(self.root["/ParentTree"].get_object(), key, 0)
        if value is None:
            return None
        value = value.get_object()
        return value if isinstance(value, ArrayObject) else None

    def role(self, elem) -> str:
        """The element's standard type, through the file's RoleMap (InDesign's Body_indent_only_2 -> P)."""
        if "/NS" in elem:
            return NOT_KNOWN
        name = str(elem.get("/S", ""))
        role_map = self.root.get("/RoleMap")
        role_map = role_map.get_object() if role_map is not None else {}
        for _ in range(10):
            if name not in role_map:
                break
            name = str(role_map[name])
        return name

    def said(self, elem_ref) -> tuple[str, str] | None:
        """What the element or a tag above it already says instead of its content: ("spoken", text) when its Alt
        or ActualText has words a person says for math, ("words", text) for any other Alt or ActualText,
        ("formula", "") inside a Formula tag that says nothing. None when nothing says anything."""
        node = elem_ref
        for _ in range(MAX_UP):
            obj = node.get_object() if node is not None else None
            if not isinstance(obj, DictionaryObject) or obj.get("/Type") == "/StructTreeRoot":
                return None
            for key in ("/ActualText", "/Alt"):
                text = str(obj.get(key, "") or "").strip()
                if text:
                    return ("spoken" if SPOKEN.search(text) else "words", text)
            role = self.role(obj)
            if role == "/Formula":
                return ("formula", "")
            if role == NOT_KNOWN:
                return ("not_known", "")
            node = obj.get("/P")
        return None

    def mcids_listed(self, page_ref) -> set[int]:
        """Every MCID on this page that some tag in the tree lists."""
        return set(self._mcid_uses().get(page_ref.idnum, {}))

    def _mcid_uses(self) -> dict[int, dict[int, int]]:
        """{page object number: {MCID: how many times a tag in the tree lists it}}, counted once per file."""
        if getattr(self, "_uses", None) is None:
            uses: dict[int, dict[int, int]] = {}
            seen: set[int] = set()
            stack = [(self.root.get("/K"), None)]
            while stack:
                node, above_page = stack.pop()      # a tag with no /Pg takes the page of the nearest tag above
                if isinstance(node, IndirectObject):
                    if node.idnum in seen:
                        continue
                    seen.add(node.idnum)
                obj = node.get_object() if node is not None else None
                if isinstance(obj, ArrayObject):
                    stack.extend((kid, above_page) for kid in obj)
                    continue
                if not isinstance(obj, DictionaryObject) or "/MCID" in obj or obj.get("/Type") == "/OBJR":
                    continue
                own_page = obj.get("/Pg", above_page)
                for kid in _kid_list(obj):
                    kid_obj = kid.get_object() if isinstance(kid, IndirectObject) else kid
                    if isinstance(kid_obj, DictionaryObject) and "/MCID" in kid_obj:
                        page = kid_obj.get("/Pg", own_page)
                        mcid = _whole(kid_obj["/MCID"])
                    elif isinstance(kid_obj, (int, NumberObject)) and not isinstance(kid_obj, bool):
                        page, mcid = own_page, int(kid_obj)
                    else:
                        stack.append((kid, own_page))
                        continue
                    if isinstance(page, IndirectObject) and mcid is not None and "/Stm" not in (
                            kid_obj if isinstance(kid_obj, DictionaryObject) else {}):
                        per_page = uses.setdefault(page.idnum, {})
                        per_page[mcid] = per_page.get(mcid, 0) + 1
            self._uses = uses
        return self._uses

    def plan_into_tags(self, page_ref, parents, segments: dict[int, list[Segment]]) -> tuple[dict, dict[int, str]]:
        """Plan, without changing anything, where each formula goes. Returns (plan, {formula: why not})."""
        failed: dict[int, str] = {}
        lists, refs = {}, {}
        by_elem: dict[int, list[int]] = {}
        for old, segs in segments.items():
            ref = parents[old] if old < len(parents) else None
            if not isinstance(ref, IndirectObject):
                _fail(failed, segs, "tags_do_not_match")
                continue
            refs[ref.idnum] = ref
            by_elem.setdefault(ref.idnum, []).append(old)
        uses = self._mcid_uses().get(page_ref.idnum, {})
        for idnum, olds in by_elem.items():
            for old in olds:
                if uses.get(old, 0) != 1:              # listed by two tags (or by none the tree reaches)
                    _fail(failed, segments[old], "tags_do_not_match")
            entries, found = self._split_kids(refs[idnum], page_ref, segments, olds)
            for old in olds:
                if found.get(old) != 1:
                    _fail(failed, segments[old], "tags_do_not_match")
            lists[idnum] = entries
        if failed:
            return {}, failed
        holder = {}
        for f in sorted({s.label[1] for segs in segments.values() for s in segs if s.label != WORDS}):
            where = self._gather(f, lists, refs)
            if isinstance(where, str):
                failed[f] = where
            else:
                holder[f] = where
        return {"lists": lists, "refs": refs, "holder": holder}, failed

    def pieces_to_join(self, plan: dict) -> dict[int, list[int]]:
        """{formula: the MCIDs of its pieces} for each formula that may become one marked piece. A tag of the file that
        holds a part of the math (a Span around a small 2) is never dropped: the one piece goes inside it. So it must be
        the only such tag, holding all of the math, or they must all be Spans, which may sit inside each other."""
        out, plan["inside"] = {}, {}
        for f, idnum in plan["holder"].items():
            mine = [e for e in plan["lists"][idnum] if _is(e, f)]
            tags, mcids = self._lifted(mine, plan["lists"])
            if mcids is None or (tags and any(self.role(t.get_object()) != "/Span" for t in tags)
                                 and (len(tags) > 1 or len(mine) > 1)):
                continue
            out[f], plan["inside"][f] = mcids, tags
        return out

    def _lifted(self, entries: list, lists: dict) -> tuple[list, list | None]:
        """The tags inside a formula, from the outside in and from first to last, and the MCIDs of all its pieces.
        (.., None) when something else is in there."""
        tags, mcids = [], []
        for e in entries:
            if e[0] in ("f", "w"):
                mcids.append(e[3] if e[0] == "f" else e[2])
                continue
            ref = e[2] if e[0] == "lift" else e[1]
            if not isinstance(ref, IndirectObject) or ref.idnum not in lists:
                return tags, None
            more, inner = self._lifted(lists[ref.idnum], lists)
            if inner is None:
                return tags, None
            tags += [ref] + more
            mcids += inner
        return tags, mcids

    def _hold_one_piece(self, formula, joined: Joined, tags: list, page_ref, parents) -> None:
        """The Formula holds one marked piece, or the file's own tags that were inside it and, in the last, the piece."""
        holder = formula
        for tag in tags:
            holder.get_object()[NameObject("/K")] = ArrayObject([tag])
            tag.get_object()[NameObject("/P")] = holder
            holder = tag
        page = holder.get_object().get("/Pg")
        here = isinstance(page, IndirectObject) and page.idnum == page_ref.idnum
        holder.get_object()[NameObject("/K")] = ArrayObject([NumberObject(joined.mcid) if here else DictionaryObject({
            NameObject("/Type"): NameObject("/MCR"), NameObject("/Pg"): page_ref, NameObject("/MCID"): NumberObject(joined.mcid)})])
        while len(parents) <= joined.mcid:
            parents.append(NullObject())
        for m in joined.gone:
            if m < len(parents):
                parents[m] = NullObject()
        parents[joined.mcid] = holder

    def apply_into_tags(self, page_ref, parents, plan: dict, alts: dict[int, str], mathml: dict[int, str] | None = None,
                        joined: dict[int, Joined] | None = None) -> None:
        lists, refs = plan["lists"], plan["refs"]
        mcid_parent: dict[int, IndirectObject] = {}
        one_piece: list = []
        for f, idnum in sorted(plan["holder"].items()):
            entries = lists[idnum]
            mine = [n for n, e in enumerate(entries) if _is(e, f)]
            formula = self._new_elem("/Formula", refs[idnum], page_ref, alt=alts[f], mathml=(mathml or {}).get(f))
            kids = formula.get_object()["/K"]
            for e in entries[mine[0]:mine[-1] + 1]:
                if joined and f in joined:
                    break
                kids.append(e[2])
                if e[0] == "f":
                    mcid_parent[e[3]] = formula
                else:                                   # a tag that holds only this math goes inside the Formula
                    e[2].get_object()[NameObject("/P")] = formula
            if joined and f in joined:
                one_piece.append((formula, joined[f], plan["inside"][f]))
                for tag in plan["inside"][f]:
                    lists.pop(tag.idnum)
            lists[idnum] = entries[:mine[0]] + [("keep", formula)] + entries[mine[-1] + 1:]
        for idnum, entries in lists.items():
            k = ArrayObject()
            for e in entries:
                k.append(e[1] if e[0] in ("keep", "w") else e[2])
                if e[0] == "w":
                    mcid_parent[e[2]] = refs[idnum]
            refs[idnum].get_object()[NameObject("/K")] = k
        while len(parents) <= max(mcid_parent, default=-1):
            parents.append(NullObject())
        for m, ref in mcid_parent.items():
            parents[m] = ref
        for formula, how, tags in one_piece:
            self._hold_one_piece(formula, how, tags, page_ref, parents)

    def _split_kids(self, ref, page_ref, segments, olds) -> tuple[list, dict[int, int]]:
        elem = ref.get_object()
        own_page = elem.get("/Pg")
        found: dict[int, int] = {}
        entries: list = []
        for kid in _kid_list(elem):
            m = _mcid_of(kid, own_page, page_ref)
            if m is None or m not in olds:
                entries.append(("keep", kid))
                continue
            found[m] = found.get(m, 0) + 1
            for seg in segments[m]:
                item = _mc_item(kid, seg)
                entries.append(("w", item, seg.mcid) if seg.label == WORDS else ("f", seg.label[1], item, seg.mcid))
        return entries, found

    def _gather(self, f: int, lists: dict, refs: dict):
        """The one element the formula goes into (its id), or why there is none. A tag that holds only this
        formula's math is gathered into its parent, so a formula cut across a Span and its P goes into the P."""
        for _ in range(MAX_LIFTS):
            holders = [idnum for idnum, entries in lists.items() if any(_is(e, f) for e in entries)]
            if len(holders) == 1:
                idnum = holders[0]
                entries = lists[idnum]
                mine = [n for n, e in enumerate(entries) if _is(e, f)]
                if mine != list(range(mine[0], mine[-1] + 1)):
                    return "words_inside_the_math"
                role = self.role(refs[idnum].get_object())
                if role == NOT_KNOWN:
                    return "tag_kind_not_known"
                if role in HOLD_SET_KINDS:
                    return "would_change_a_table_or_list"
                if role != "/Figure":
                    return idnum
                if len(mine) != len(entries):
                    return "inside_a_figure"
                holders = [idnum]           # a Figure that is only this math: the Formula goes around it
            elif not holders:
                return "tags_do_not_match"
            whole = [h for h in holders if all(_is(e, f) for e in lists[h])]
            if not whole:
                return "math_crosses_two_tags"
            for idnum in whole:
                why = self._lift(f, idnum, lists, refs)
                if why:
                    return why
        return "math_crosses_two_tags"

    def _lift(self, f: int, idnum: int, lists: dict, refs: dict) -> str | None:
        role = self.role(refs[idnum].get_object())
        if role == NOT_KNOWN:
            return "tag_kind_not_known"
        if role in FIXED_PARTS:
            return "would_change_a_table_or_list"
        parent = refs[idnum].get_object().get("/P")
        if not isinstance(parent, IndirectObject) or parent.get_object().get("/Type") == "/StructTreeRoot":
            return "math_crosses_two_tags"
        if parent.idnum not in lists:
            refs[parent.idnum] = parent
            lists[parent.idnum] = [("keep", kid) for kid in _kid_list(parent.get_object())]
        spots = [n for n, e in enumerate(lists[parent.idnum])
                 if e[0] == "keep" and isinstance(e[1], IndirectObject) and e[1].idnum == idnum]
        if len(spots) != 1:
            return "tags_do_not_match"
        lists[parent.idnum][spots[0]] = ("lift", f, refs[idnum])
        lists[idnum] = [("w", e[2], e[3]) if e[0] == "f" else ("keep", e[2]) if e[0] == "lift" else e
                        for e in lists[idnum]]
        return None


def _is(entry, f: int) -> bool:
    return entry[0] in ("f", "lift") and entry[1] == f


def _fail(failed: dict, segs: list[Segment], why: str) -> None:
    for s in segs:
        if s.label != WORDS:
            failed.setdefault(s.label[1], why)


def _kid_list(elem) -> list:
    k = elem.get("/K")
    if k is None:
        return []
    obj = k.get_object() if isinstance(k, IndirectObject) else k
    if isinstance(obj, ArrayObject):
        return list(obj)
    return [k]


def _mcid_of(kid, own_page, page_ref) -> int | None:
    """The MCID a kid names on this page (None for elements, other pages, and form streams)."""
    obj = kid.get_object() if isinstance(kid, IndirectObject) else kid
    if isinstance(obj, (int, NumberObject)) and not isinstance(obj, bool):
        page = own_page
        mcid = int(obj)
    elif isinstance(obj, DictionaryObject) and "/MCID" in obj and obj.get("/Type", "/MCR") == "/MCR" \
            and "/Stm" not in obj:
        if obj.get("/Type") is None:                # the spec asks for /Type /MCR; without it readers disagree
            raise ValueError("a marked-content reference with no /Type")
        page = obj.get("/Pg", own_page)
        mcid = _whole(obj["/MCID"])
        if mcid is None:
            raise ValueError("an MCID that is not a whole number")
    else:
        return None
    if not isinstance(page, IndirectObject) or page.idnum != page_ref.idnum:
        return None
    return mcid


def _mc_item(kid, seg: Segment):
    """The kid for one segment, in the same form as the kid it was cut from (a number, or an MCR dictionary)."""
    obj = kid.get_object() if isinstance(kid, IndirectObject) else kid
    if not isinstance(obj, DictionaryObject):
        return NumberObject(seg.mcid)
    if seg.mcid == seg.old:
        return kid
    copy = DictionaryObject({key: value for key, value in obj.items()})
    copy[NameObject("/MCID")] = NumberObject(seg.mcid)
    return copy


def _whole(value) -> int | None:
    value = value.get_object() if isinstance(value, IndirectObject) else value
    if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) != int(value):
        return None
    return int(value)


def _number_tree_get(node, key: int, depth: int):
    if depth > 32:
        return None
    nums = node.get("/Nums")
    if nums is not None:
        nums = nums.get_object()
        for k in range(0, len(nums) - 1, 2):
            if int(nums[k]) == key:
                return nums[k + 1]
    for kid in node.get("/Kids", []) or []:
        kid = kid.get_object()
        limits = kid.get("/Limits")
        if limits is not None and not int(limits[0]) <= key <= int(limits[1]):
            continue
        found = _number_tree_get(kid, key, depth + 1)
        if found is not None:
            return found
    return None


def _parent_keys(tree) -> set[int]:
    out: set[int] = set()
    nums = tree.get("/Nums")
    if nums is not None:
        nums = nums.get_object()
        out.update(int(nums[k]) for k in range(0, len(nums), 2))
    for kid in tree.get("/Kids", []) or []:
        out |= _parent_keys(kid.get_object())
    return out
