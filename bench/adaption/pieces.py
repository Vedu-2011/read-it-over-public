"""The real practice pieces, what the app does with each one, and what the app's rules say when they are given the box.

Practice sets only (DEV-3, DEV-4, DEV-5). Any other document stops the run. No model is used here.
"""
from __future__ import annotations

import io
import re
from collections import defaultdict
from pathlib import Path

from pypdf import PdfReader

from bench.adaption.marks import from_page
from bench.normalize import normalize_speech
from bench.same_height import with_same_height
from bench.score import FROZEN_C_DOCS, frozen_path, read_jsonl
from bench.worksheets_report import loose, outcomes
from data import worksheets, worksheets4, worksheets5
from engine.added import look
from engine.check import check
from engine.dev.dev_table import region_box
from engine.dev.labelmap import roots_in
from engine.glyphs import read_pages
from engine.reader import read
from engine.rules import PageMath, RegionParser

BENCH = Path(__file__).resolve().parents[1]
STYLE = "over"                                              # the style every practice report uses
SETS = {
    "dev3": ("DEV-3", BENCH / "worksheets-dev3.jsonl", worksheets.DEV3, worksheets.file_rows),
    "dev4": ("DEV-4", BENCH / "dev4.jsonl", worksheets4.WS4, worksheets4.file_rows),
    "dev5": ("DEV-5", BENCH / "dev5.jsonl", worksheets5.WS5, worksheets5.file_rows),
}


def right(said: str | None, label: str, wide: bool = False) -> bool:
    """bench/score.py's rule on the whole reply; `wide` adds the project's fixed wording list."""
    if not said or not said.strip():
        return False
    same = normalize_speech(said) == normalize_speech(label)
    return same or (wide and loose(said) == loose(label))


BROKEN = re.compile("[\ufffd\ue000-\uf8ff]")


def shown_guess(reading: dict | None) -> str | None:
    """The "My guess" the app already shows beside a "Can't tell" (guessOf in web/lib/readings.ts)."""
    words = (reading or {}).get("speech") or ""
    return None if BROKEN.search(words) else words.strip() or None


def load_labels(name: str) -> list[dict]:
    _, path, folder, table = SETS[name]
    labels = read_jsonl(path, label=True, frozen=False)
    known = {d for d, row in table().items() if row.get("split", name) == name}
    for doc in {lb["doc"] for lb in labels}:
        if doc not in known or doc.lower() in FROZEN_C_DOCS or frozen_path(folder / f"{doc}.pdf"):
            raise SystemExit(f"refusing: {doc} is not a {name} practice document")
    if any(lb.get("split") != name for lb in labels):
        raise SystemExit(f"refusing: {path.name} holds a label of another set")
    return labels


def marks_inside(page, bbox, margin: float = 1.0) -> tuple[list[int], list[int]]:
    """The letters and bars marks.from_page puts in the prompt, as the engine's own numbers (tested against it)."""
    x0, y0, x1, y1 = bbox[0] - margin, bbox[1] - margin, bbox[2] + margin, bbox[3] + margin
    inside = lambda b: x0 <= (b[0] + b[2]) / 2 <= x1 and y0 <= (b[1] + b[3]) / 2 <= y1
    return ([g.i for g in page.glyphs if g.visible and inside(g.bbox) and (g.ch is None or g.ch.strip())],
            [k for k, ln in enumerate(page.lines) if ln.visible and ln.kind == "hbar" and inside(ln.bbox)])


def rules_with_box(page, label: dict) -> str | None:
    """The app's rules and its own check on the letters in the label's box. None = "Can't tell"."""
    math = PageMath(page)
    letters, lines = marks_inside(page, label["bbox"])
    if not letters:
        return None
    try:
        tree = RegionParser(math).parse(letters, lines, roots_in(math, letters))
        result = check(page, letters, lines, tree, region_box(math, letters, lines), STYLE)
    except Exception:  # noqa: BLE001 (the app does the same: one odd formula is "Can't tell")
        return None
    return result.speech if result.status == "ok" else None


def apps_guess(page, pdf_page, reader, label: dict) -> str | None:
    """What the app suggests when a teacher draws this box (engine/added.py). It is a guess: the app never calls it sure.
    The app's own readings are not handed over: marks it has already read would be "taken", and get no guess."""
    return look(page, pdf_page, reader, label["bbox"], style=STYLE)["guess"]


def load_pieces(name: str) -> list[dict]:
    """One row per label: the prompt, the label, and what the app, its rules and its own guess said."""
    title, _, folder, _ = SETS[name]
    by_doc = defaultdict(list)
    for label in load_labels(name):
        by_doc[label["doc"]].append(label)
    pieces = []
    for doc, labels in sorted(by_doc.items()):
        pdf = (folder / f"{doc}.pdf").read_bytes()
        numbers = sorted({lb["page"] for lb in labels})
        pages = {p.page: p for p in read_pages(pdf, numbers)}
        file = PdfReader(io.BytesIO(pdf))
        readings = [{**r, "glyphs": [], "tree": None} for r in read(pdf, doc=doc, pages=numbers, fraction_style=STYLE)]
        rows, _ = outcomes(with_same_height(labels, lambda _: pdf), with_same_height(readings, lambda _: pdf), rule="same")
        for row in rows:
            label, got = row["label"], row["reading"]
            number = label["page"]
            pieces.append({
                "key": f"{name}/{doc}/{label['id']}", "set": title, "doc": f"{name}/{doc}", "label": label["speech"],
                "prompt": from_page(pages[number], label["bbox"]),
                "app": got["speech"] if got and got["status"] == "ok" else None,
                "app_did": "missed" if got is None else "can't tell" if got["status"] != "ok" else "answered",
                "shown": shown_guess(got),
                "rules": rules_with_box(pages[number], label),
                "guess": apps_guess(pages[number], file.pages[number - 1], file, label),
            })
    return pieces


def all_pieces() -> list[dict]:
    return [piece for name in SETS for piece in load_pieces(name)]
