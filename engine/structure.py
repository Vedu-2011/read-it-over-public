"""Edit the PDF's tag tree (structure tree): add a page's paragraphs and Formula elements with Alt text."""
from __future__ import annotations

from pypdf import PdfWriter
from pypdf.generic import (ArrayObject, DictionaryObject, IndirectObject, NameObject, NumberObject,
                           TextStringObject)

from .marking import Unit

MAX_SEARCH = 4000   # struct elements visited when looking for where a page belongs


class StructEditor:
    def __init__(self, writer: PdfWriter):
        self.w = writer
        self.catalog = writer._root_object
        self.created_tree = False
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
                 formula_alts: dict[int, str]) -> dict:
        """Make a Div for the page with one P per text block. A Formula goes right after its host text (the words
        just left of it on the same line), even when it is drawn later; with no host, into the P where its first
        piece is drawn."""
        container = self.container_ref.get_object()
        div_ref = self._add(DictionaryObject({
            NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject("/Div"),
            NameObject("/P"): self.container_ref, NameObject("/Pg"): page_ref, NameObject("/K"): ArrayObject()}))
        div = div_ref.get_object()
        hosted = {f for unit in units for f in unit.then}
        formulas = {f: self._new_elem("/Formula", None, page_ref, alt=formula_alts[f])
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

        for unit in units:
            kind = unit.owner[0]
            key = unit.owner if kind == "x" else ("t", unit.block)
            if kind == "f":
                f = unit.owner[1]
                if f not in hosted and f not in attached:
                    attach(f, paragraph(key))
                formulas[f].get_object()["/K"].append(NumberObject(unit.mcid))
                mcid_owner[unit.mcid] = formulas[f]
                continue
            p_ref = paragraph(key)
            p_ref.get_object()["/K"].append(NumberObject(unit.mcid))
            mcid_owner[unit.mcid] = p_ref
            for f in unit.then:
                attach(f, p_ref)
        for f in formulas:                      # host text never drawn: fall back to the end of the page
            if f not in attached:
                attach(f, paragraph(("late", f)))
        key = self._register_parents(page_ref, mcid_owner)
        kids = self._kids(container)
        kids.insert(self._insert_at(kids, page_number), div_ref)
        return {"struct_parents": key, "paragraphs": len(paragraphs), "formulas": len(formulas),
                "formulas_after_host_text": len(hosted & attached), "mcids": len(mcid_owner)}

    def _new_elem(self, role: str, parent: IndirectObject | None, page_ref: IndirectObject, alt: str | None = None):
        d = DictionaryObject({
            NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject(role),
            NameObject("/Pg"): page_ref, NameObject("/K"): ArrayObject()})
        if parent is not None:
            d[NameObject("/P")] = parent
        if alt is not None:
            d[NameObject("/Alt")] = TextStringObject(alt)
        return self._add(d)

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


def _parent_keys(tree) -> set[int]:
    out: set[int] = set()
    nums = tree.get("/Nums")
    if nums is not None:
        nums = nums.get_object()
        out.update(int(nums[k]) for k in range(0, len(nums), 2))
    for kid in tree.get("/Kids", []) or []:
        out |= _parent_keys(kid.get_object())
    return out
