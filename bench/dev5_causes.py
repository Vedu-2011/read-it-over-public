"""DEV-5 causes: sort every miss, every can't tell and every wrong-but-ok of the first look by general cause, with a picture. Lane fh9, job 040.

    ~/Hackathons/ForgeHacks/.venv/bin/python -m bench.dev5_causes

Reads the saved first-look run (~/Hackathons/_data/forge/worksheets5/run/rows.json and readings.json, default mode). It never
runs the engine's reader again. It only uses engine.glyphs to see whether the page has text under a label. Writes causes.md and
causes/*.png next to the run, outside git, for lane fh4. The causes are sorted by rules written here. Where a rule can't tell,
the hand notes in NOTES name a cause, and each note says why.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pypdfium2 as pdfium

from bench.normalize import normalize_speech
from bench.score import FROZEN_C_DOCS, frozen_path
from bench.worksheets_report import loose
from bench.worksheets_cases import draw_case
from data.worksheets5 import WS5
from engine.glyphs import read_pages

RUN = WS5 / "run"
OUT_MD = WS5 / "causes.md"
OUT_DIR = WS5 / "causes"
MODE = "rules"
RULE = "same"   # the leading box rule (docs/CONTRACTS.md, Dec 23 2026); the old rule's rows are in rows.json too
NEAR = 0.3   # a reading overlapping the label this much (but under the scorer's 0.5) was read at the same place
UNREADABLE = 0.2   # share of a page's glyphs with no usable character above which the page text is unreadable
SHORT = 6   # words in a short expression's label
WIDE, WIDE_RIGHT = 700, 500   # a page wider than this (landscape) and a label starting right of this x

CAUSES = {
    "math_font_no_char": "Word math font (Cambria Math) glyphs with no character for (, ), = and the like: the engine reads "
                         "\"\ufffd\" or doubled letters (pp, jj), so the reading is can't tell or cut short. Some of these also "
                         "sit under half overlap, but the missing characters are the real problem",
    "box_offset_only": "Read right, word for word, at about the same place, but the boxes still do not pair under the "
                       "same-height rule. A box question, not a reading mistake",
    "picture_or_handwriting": "No text under the math, so there is nothing to read without matching shapes or OCR. In DEV-5 "
                              "every case is typed math drawn as filled vector shapes in the ALFM books (Prince): checked "
                              "with PyMuPDF, the box holds filled paths, no characters and no image. That includes the "
                              "long divisions there. DEV-4's 18 were the same kind (wmcs-integers) plus fractions in a "
                              "picture (map-soup)",
    "prince_no_text_map": "The page's text has no usable character map (letters come out shifted, \"I=:\" for \"the\") "
                          "and its math is drawn as shapes (Prince)",
    "wide_page_right_side": "Plain one-line math on the right side of a wide (landscape, 792 pt) page: the trained finder "
                            "scores the \u00d7 there 0.07 to 0.12, under its 0.7 cut, so the line is dropped",
    "long_division": "Long division drawn as divisor ) dividend under a line (6.4)90.24), not picked up",
    "words_in_chain": "A line that mixes words and math (\"total parts = 5 + 3 + 2 = 10 parts\", \"x = 12 workers\"): the "
                      "engine reads only the math part, or nothing, and the label spans the whole line",
    "ratio_colon": "Ratio with a colon (24 : 36, 5 : 3 : 2, a : b = c : d) not picked up",
    "unit_after_number": "Number with a square unit (136.4 ft\u00b2) not picked up as math",
    "split": "One labeled chain read as two or more pieces",
    "short_not_found": "Short expression in a line of words not picked up (GCF = 7, p\u00b2, ab, 2x, 25p; in DEV-5 a > 0 "
                        "and 4 \u00d7 5)",
    "percent_in_words": "A percent in a sentence (70%, 112%, 15%) not picked up. A kind of short expression in words, "
                        "kept apart because it is common in word problems",
    "blank_boxes": "Answer blanks standing in for a number or a sign: a box (\u25a1 \u2022 \u25a1 = \u221212; in DEV-5 a box "
                   "between two expressions for <, > or =), a dotted or underlined answer line (2 348 cm\u00b2 = ....... m\u00b2), "
                   "or a ? (2/3 = ?/15): not read, or only the part on one side of the blank is read",
    "trailing_equals": "An exercise that ends in = with empty space for the answer (8 + 11 =): the engine reads the "
                       "math before the = right but leaves the = unused, so it says can't tell (glyph_unused)",
    "root_sign": "A square or cube root sign not read: the root is dropped, or a cube root's small 3 is read as a "
                 "digit (\u221b\u221264 read as 3 \u221264), so the engine says can't tell (unknown_symbol)",
    "read_right_not_sure": "Read right (word for word, or with the wording the scorer allows) at the right place, but "
                           "under the engine's sure cut (low_confidence or glyph_unused): plain stacked fractions on an "
                           "STA test page, one-line division and subtraction in the ALFM book, 6 \u00d7 8 = 48 in a sentence",
    "one_big_glyph": "The math is drawn as one big glyph with no character, so nothing is found",
    "wording_end_sub": "Wrong but ok: the engine says \"end sub\" after a subscript where the label does not. The scorer "
                       "counts this as more than wording",
    "cant_tell_other": "Found at the right place but cut short or with an extra piece, and the engine said it can't tell "
                        "(its own reason is in each line)",
    "other": "Other",
}


# Count of each cause in DEV-4 (~/Hackathons/_data/forge/worksheets4/causes.md, Dec 23 2026, first look on engine b3c2baa, before fh4's
# fixes). A cause found in both DEV-4 and DEV-5 is listed first: it is general, not one file's quirk.
DEV4 = {"math_font_no_char": 66, "picture_or_handwriting": 18, "box_offset_only": 16, "prince_no_text_map": 8,
        "short_not_found": 7, "words_in_chain": 6, "wide_page_right_side": 6, "ratio_colon": 4, "unit_after_number": 3,
        "long_division": 3, "blank_boxes": 2, "wording_end_sub": 1}


def overlap(a, b) -> float:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x1 - x0) * max(0, y1 - y0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def centre_in(box, outer, margin=2.0) -> bool:
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return outer[0] - margin <= x <= outer[2] + margin and outer[1] - margin <= y <= outer[3] + margin


def guard(doc: str) -> Path:
    path = WS5 / f"{doc}.pdf"
    if doc.lower() in FROZEN_C_DOCS or frozen_path(path):
        raise SystemExit(f"refusing a frozen document: {doc}")
    return path


def page_glyphs(rows) -> dict:
    want = defaultdict(set)
    for row in rows:
        want[row["label"]["doc"]].add(row["label"]["page"])
    out = {}
    for doc, pages in want.items():
        for content in read_pages(guard(doc).read_bytes(), sorted(pages)):
            out[(doc, content.page)] = content
    return out


def unreadable(content) -> bool:
    """Most of the page's text has no character, or only a stand-in one: the fonts carry no usable character map."""
    chars = [g.ch for g in content.glyphs if g.ch is None or g.ch.strip()]
    bad = sum(ch is None or ch == "\ufffd" or not ch.isprintable() for ch in chars)
    return bool(chars) and bad / len(chars) > UNREADABLE


def features(row, readings, content) -> dict:
    box = row["label"]["bbox"]
    near = sorted(((overlap(box, r["bbox"]), r) for r in readings if overlap(box, r["bbox"]) > 0), key=lambda t: -t[0])
    inside = [r for r in readings if centre_in(r["bbox"], box)]
    glyphs = [g for g in content.glyphs if g.visible and centre_in(g.bbox, box) and (g.ch is None or g.ch.strip())]
    big = [g for g in content.glyphs if centre_in(g.bbox, box) and (g.bbox[3] - g.bbox[1]) > 3 * (box[3] - box[1])]
    text = "".join(g.ch or "" for g in sorted(glyphs, key=lambda g: g.bbox[0]))
    return {"best": near[0][1] if near else None, "best_overlap": round(near[0][0], 2) if near else 0.0,
            "pieces": len(inside), "glyphs": len(glyphs), "no_char": sum(g.ch is None or g.ch == "\ufffd" for g in glyphs),
            "big": len(big), "text": text, "unreadable": unreadable(content),
            "page_width": content.mediabox[2] - content.mediabox[0]}


def same_words(reading, label) -> bool:
    return bool(reading and reading.get("speech")) and normalize_speech(reading["speech"]) == normalize_speech(label["speech"])


def cause(row, f) -> str:
    label, best = row["label"], f["best"]
    if row["result"] == "wrong_ok":
        return "wording_end_sub" if "end sub" in (row["reading"] or {}).get("speech", "") else "other"
    if row["result"] == "cant_tell":
        return cant_tell_cause(row, f)
    if f["unreadable"]:
        return "prince_no_text_map"
    if not f["glyphs"]:
        return "picture_or_handwriting"
    if f["big"] and not best:
        return "one_big_glyph"
    if f["no_char"]:
        return "math_font_no_char"
    if "blank" in label["speech"].split():
        return "blank_boxes"
    if best and f["best_overlap"] >= NEAR and best["status"] == "ok" and same_words(best, label):
        return "box_offset_only"
    if not best and "divided by" in label["speech"] and not any(ch in f["text"] for ch in "\u00f7/"):
        return "long_division"
    if ":" in f["text"]:
        return "ratio_colon"
    if "square feet" in label["speech"]:
        return "unit_after_number"
    if not best and f["page_width"] > WIDE and label["bbox"][0] > WIDE_RIGHT:
        return "wide_page_right_side"
    if not best and label["speech"].endswith("percent") and len(label["speech"].split()) <= SHORT:
        return "percent_in_words"
    if re.search(r"[a-z]{3,}", f["text"]):        # words in the line come first: "Cost price = R240" is short too
        return "words_in_chain"
    if not best and len(label["speech"].split()) <= SHORT:
        return "short_not_found"
    if f["pieces"] >= 2:
        return "split"
    return "other"


def cant_tell_cause(row, f) -> str:
    label, got = row["label"]["speech"], (row["reading"] or {}).get("speech", "")
    if f["unreadable"]:
        return "prince_no_text_map"
    if f["no_char"]:
        return "math_font_no_char"
    if label.endswith(" equals") and not got.endswith(" equals"):
        return "trailing_equals"
    if "root" in label and "root" not in got:
        return "root_sign"
    if loose(got) == loose(label):
        return "read_right_not_sure"
    if got and loose(label).endswith(loose(got)) and re.search(r"[a-z]{3,}", f["text"]):
        return "words_in_chain"
    return "cant_tell_other"


NOTES: dict[tuple[str, str], tuple[str, str]] = {   # (doc, label id) -> (cause, why), filled after looking at the crops
    **{("alfm5", f"p120-e{n}"): ("picture_or_handwriting", "hand note: the fraction is filled shapes like the rest of the "
                                 "page's math (PyMuPDF: filled paths, no characters); the few glyphs under the box are "
                                 "the words beside it") for n in (3, 4, 10)},
    **{("alfm4", f"p228-e{n}"): ("blank_boxes", "hand note: also, the page draws each letter twice (fake bold), so the "
                                 "engine reads \"d d e e c c\"") for n in (2, 3)},
    ("siy-gr7a", "p253-e2"): ("blank_boxes", "hand note: also, the engine read the decimal comma in 5,104 (five point one "
                              "zero four in South Africa) as a thousands comma, \"five thousand one hundred four\"; it said "
                              "can't tell here, but a sure reading like this would be wrong"),
}


def main() -> None:
    rows = json.loads((RUN / "rows.json").read_text())[MODE][RULE]
    readings = json.loads((RUN / "readings.json").read_text())[MODE]
    by_page = defaultdict(list)
    for r in readings:
        by_page[(r["doc"], r["page"])].append(r)
    cases = [r for r in rows if r["result"] in ("missed", "cant_tell", "wrong_ok")]
    contents = page_glyphs(cases)
    OUT_DIR.mkdir(exist_ok=True)
    for old in OUT_DIR.glob("case-*.png"):        # this script's own output only, rebuilt every run
        old.unlink()
    sorted_cases = defaultdict(list)
    for n, row in enumerate(cases, 1):
        label = row["label"]
        f = features(row, by_page[(label["doc"], label["page"])], contents[(label["doc"], label["page"])])
        name, why = NOTES.get((label["doc"], label["id"]), (cause(row, f), ""))
        shown = row["reading"] or f["best"]
        pdf = pdfium.PdfDocument(str(guard(label["doc"])))
        try:
            picture = draw_case(pdf, {"label": label, "reading": shown}, OUT_DIR / f"case-{n:03d}.png")
        finally:
            pdf.close()
        sorted_cases[name].append({"n": n, "row": row, "f": f, "why": why, "shown": shown, "picture": picture.name})
    write(sorted_cases, len(cases))
    print(json.dumps({k: len(v) for k, v in sorted(sorted_cases.items(), key=lambda kv: -len(kv[1]))}))


def write(sorted_cases, total: int) -> None:
    order = sorted(sorted_cases, key=lambda k: (k not in DEV4, -len(sorted_cases[k])))
    lines = ["# DEV-5 causes: every miss, every can't tell and every wrong but ok of the first look, by general cause", "",
             "Lane fh9, job 040, for lane fh4 (job 080). Made from the saved first-look run (default engine, mode `rules`, "
             "scored with the same-height box rule, which leads since Dec 23); the engine's reader was not run again. "
             "Green box = the AI label, red box = the engine reading that overlaps it most (none drawn if nothing "
             "overlaps). Pictures are in causes/ next to this file.", "",
             "After fh4 fixes these, the DEV-5 files are practice like the rest. Only the first-look numbers in "
             "docs/evidence/DEV5-FIRST-LOOK.md stay honest, because they were measured before anyone looked at these cases.", "",
             "The rules that sort the cases are in bench/dev5_causes.py; each case gets the first rule that fits, in the "
             "order the code checks them. Hand notes (NOTES in the code) name the cause where a rule can't tell, and say "
             "why. I looked at the pictures for every cause to check the rule.", "",
             "Causes found in BOTH DEV-4 and DEV-5 come first: they are general, not one file's quirk. The DEV-4 column is "
             "from ~/Hackathons/_data/forge/worksheets4/causes.md (first look on engine b3c2baa, old box rule, before fh4's "
             "fixes), so the two columns were not measured the same way; box_offset_only in particular mostly goes away "
             "under the same-height rule.", "",
             "Three things seen in the pictures that are not causes of their own: Siyavula (South Africa) writes "
             "decimals with a comma (5,104 = five point one zero four), and the engine reads it as a thousands comma; one "
             "ALFM page draws each letter twice (fake bold); and the label box on siy-gr8a p28 \"4 \u00d7 5\" also takes in "
             "the next word \"a\" (the engine found nothing there, so the result does not change).", "",
             "DEV-4 sorted only misses and wrong but ok, so its column has no count for the can't tell causes "
             "(trailing_equals, root_sign, read_right_not_sure, cant_tell_other).", "",
             f"{total} cases. Count by cause:", "",
             "| cause | DEV-5 count | DEV-4 count (first look, before fh4's fixes) |", "|---|---:|---:|"]
    lines += [f"| {CAUSES[k]} | {len(sorted_cases[k])} | {DEV4.get(k, '—')} |" for k in order]
    for k in order:
        lines += ["", f"## {CAUSES[k]} ({len(sorted_cases[k])})", ""]
        for c in sorted_cases[k]:
            label, f, shown = c["row"]["label"], c["f"], c["shown"]
            got = (f"engine: \"{shown['speech']}\" ({shown['status']}"
                   + (f", why: {shown.get('why')}" if shown.get("status") != "ok" and shown.get("why") else "")
                   + f", overlap {f['best_overlap']})" if shown
                   else "engine: nothing overlaps")
            lines.append(f"- {label['doc']} p{label['page']} {label['id']} ({c['row']['result']}): label \"{label['speech']}\"; "
                         f"{got}; {f['glyphs']} text glyphs under the label, {f['no_char']} with no character"
                         + (f"; {c['why']}" if c["why"] else "") + f". ![case {c['n']}](causes/{c['picture']})")
    OUT_MD.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
