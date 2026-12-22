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
        self.root_ref = root if isinstance(root, IndirectObject) else self._add(root)
        self.root = self.root_ref.get_object()
        self.container_ref = self._container()
        self.page_numbers = {p.indirect_reference.idnum: n for n, p in enumerate(writer.pages, start=1)}

    # ------------------------------------------------------------------ helpers
    def _add(self, obj) -> IndirectObject:
        return self.w._add_object(obj)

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
        kids = k if isinstance(k, ArrayObject) else ([k] if k is not None else [])
        for kid in kids:
            p = self._first_page(kid, budget)
            if p is not None and (best is None or p < best):
                best = p
        return best

    # ------------------------------------------------------------------ main
    def add_page(self, page_number: int, page_ref: IndirectObject, units: list[Unit],
                 formula_alts: dict[int, str]) -> dict:
        """Make a Div for the page: one P per text block, each Formula inside the P where it first appears."""
        container = self.container_ref.get_object()
        div_ref = self._add(DictionaryObject({
            NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject("/Div"),
            NameObject("/P"): self.container_ref, NameObject("/Pg"): page_ref, NameObject("/K"): ArrayObject()}))
        div = div_ref.get_object()
        paragraphs: dict[tuple, IndirectObject] = {}
        formulas: dict[int, IndirectObject] = {}
        mcid_owner: dict[int, IndirectObject] = {}
        for unit in units:
            kind = unit.owner[0]
            if kind == "f" and unit.owner[1] in formulas:   # a later piece (e.g. the bottom) of a formula
                formulas[unit.owner[1]].get_object()["/K"].append(NumberObject(unit.mcid))
                mcid_owner[unit.mcid] = formulas[unit.owner[1]]
                continue
            key = unit.owner if kind == "x" else ("t", unit.block)
            p_ref = paragraphs.get(key)
            if p_ref is None:
                p_ref = self._new_elem("/P", div_ref, page_ref)
                paragraphs[key] = p_ref
                div["/K"].append(p_ref)
            if kind == "f":
                f = unit.owner[1]
                if f not in formulas:     # the Formula sits in the paragraph where its first piece is drawn
                    formulas[f] = self._new_elem("/Formula", p_ref, page_ref, alt=formula_alts[f])
                    p_ref.get_object()["/K"].append(formulas[f])
                formulas[f].get_object()["/K"].append(NumberObject(unit.mcid))
                mcid_owner[unit.mcid] = formulas[f]
            else:
                p_ref.get_object()["/K"].append(NumberObject(unit.mcid))
                mcid_owner[unit.mcid] = p_ref
        key = self._register_parents(page_ref, mcid_owner)
        kids = self._kids(container)
        kids.insert(self._insert_at(kids, page_number), div_ref)
        return {"struct_parents": key, "paragraphs": len(paragraphs), "formulas": len(formulas),
                "mcids": len(mcid_owner)}

    def _new_elem(self, role: str, parent: IndirectObject, page_ref: IndirectObject, alt: str | None = None):
        d = DictionaryObject({
            NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject(role),
            NameObject("/P"): parent, NameObject("/Pg"): page_ref, NameObject("/K"): ArrayObject()})
        if alt is not None:
            d[NameObject("/Alt")] = TextStringObject(alt)
        return self._add(d)

    def _register_parents(self, page_ref: IndirectObject, mcid_owner: dict[int, IndirectObject]) -> int:
        key = int(self.root.get("/ParentTreeNextKey", 0))
        tree = self.root["/ParentTree"].get_object()
        nums = tree.get("/Nums")
        used = _parent_keys(tree)
        while key in used:
            key += 1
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
