"""Detect candidate math reading-order failures and render crops for visual checks."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path
import random
import re

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageOps
from pypdf import PdfReader

from data.fetch import ROOT, MANIFEST, rows_from, source_path
from data.pdf_tags import bounds, marked_glyphs, tagged_text


@dataclass
class Expression:
    page: int
    box: tuple[float, float, float, float]
    glyph_ids: tuple[int, ...]
    kind: str
    alt: bool = False


def midpoint(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def contains_center(outer, inner):
    x, y = midpoint(inner)
    return outer[0] <= x <= outer[2] and outer[1] <= y <= outer[3]


def fraction_candidates(page, glyphs, rules):
    digits = [(glyph, *midpoint(glyph["bbox"])) for glyph in glyphs
              if re.fullmatch(r"[0-9]", glyph["ch"])]
    for line in rules:
        x0, y0, x1, y1 = line
        center = (y0 + y1) / 2
        if not 3 <= x1 - x0 <= 44:
            continue
        near = [(g, x, y) for g, x, y in digits if x0 - 0.65 <= x <= x1 + 0.65
                and 0.5 < abs(y-center) <= 1.25*g["size"]]
        sides = [[g for g, _, y in near if sign*(y-center) > 0] for sign in (1, -1)]
        if any(not side for side in sides):
            continue
        for side in sides:
            closest = min(side, key=lambda g: abs(midpoint(g["bbox"])[1]-center))
            height = midpoint(closest["bbox"])[1]
            side[:] = [g for g in side if abs(midpoint(g["bbox"])[1]-height) < 0.28*closest["size"]]
        top, bottom = (bounds(g["bbox"] for g in side) for side in sides)
        if abs(midpoint(top)[0] - midpoint(bottom)[0]) > max(2, 0.2*(x1-x0)):
            continue
        members = sides[0] + sides[1]
        # The rule should be close to the width of the text it divides.
        if x1 - x0 > 1.8*max(top[2]-top[0], bottom[2]-bottom[0]) + 1:
            continue
        yield Expression(page, bounds([line, top, bottom]),
                         tuple(sorted(g["i"] for g in members)), "fraction")


def power_candidates(page, glyphs):
    bases = [g for g in glyphs if re.fullmatch(r"[0-9A-Za-z)]", g["ch"])]
    powers = [g for g in glyphs if re.fullmatch(r"[0-9]", g["ch"])]
    by_column = defaultdict(list)
    for g in bases:
        by_column[int(g["bbox"][2] // 4)].append(g)
    for exponent in powers:
        x, y = exponent["bbox"][:2]
        size = exponent["size"]
        column = int(x // 4)
        nearby = (g for c in range(column-1, column+2) for g in by_column[c])
        for base in nearby:
            bx0, by0, bx1, _ = base["bbox"]
            base_size = base["size"]
            if not 0.35*base_size <= size <= 0.84*base_size:
                continue
            if not (-0.14*base_size <= x - bx1 <= 0.17*base_size
                    and 0.18*base_size <= y - by0 <= 0.80*base_size and x > bx0):
                continue
            if re.fullmatch(r"[A-Z]", base["ch"]) or "CombiNumerals" in base["font"]:
                continue
            yield Expression(page, bounds([base["bbox"], exponent["bbox"]]),
                             tuple(sorted((base["i"], exponent["i"]))), "exponent")
            break



def root_candidates(page, glyphs):
    for root in glyphs:
        if root["ch"] not in {"√", "∛", "∜"}:
            continue
        x0, y0, x1, y1 = root["bbox"]
        size = root["size"]
        # Some released PDFs draw a radical vinculum with a row of minus
        # glyphs. Its position distinguishes that row from a minus in the radicand.
        marks = [g for g in glyphs if g["ch"] in {"−", "-", "¯", "‾"}
                 and x0 < g["bbox"][0] < x1 + 4*size and g["bbox"][1] > y0 + .4*size
                 and g["bbox"][1] < y1 + .3*size]
        marks.sort(key=lambda g: g["bbox"][0])
        joined = []
        edge = x1
        for g in marks:
            if g["bbox"][0] - edge > .45*size:
                break
            joined.append(g)
            edge = g["bbox"][2]
        right = max(edge, x1 + .8*size)
        digits = [g for g in glyphs if re.fullmatch(r"[0-9]", g["ch"])
                  and x1-.15*size <= g["bbox"][0] < right
                  and abs(g["bbox"][1] - y0) < .4*size]
        if not digits:
            continue
        if not joined and root["i"] < min(g["i"] for g in digits):
            continue
        members = [root, *joined, *digits]
        yield Expression(page, bounds(g["bbox"] for g in members),
                         tuple(sorted(g["i"] for g in members)), "root")


def equation_candidates(page, glyphs):
    for equal in glyphs:
        if equal["ch"] != "=":
            continue
        x0, y0, x1, _ = equal["bbox"]
        size = equal["size"]
        aligned = [g for g in glyphs if abs(g["bbox"][1] - y0) <= .22*size
                   and abs(g["bbox"][0] - x0) <= 12*size and g["ch"].strip()]
        aligned.sort(key=lambda g: g["bbox"][0])
        position = aligned.index(equal)

        def side(items, edge, direction):
            result = []
            for g in items:
                box = g["bbox"]
                near, far = (box[0], box[2]) if direction == 1 else (box[2], box[0])
                if direction*(near-edge) > .7*size or not re.fullmatch(r"[0-9a-zA-Z+−×÷*/().-]", g["ch"]):
                    break
                result.append(g)
                edge = far
            return result

        visual = list(reversed(side(reversed(aligned[:position]), x0, -1)))
        visual += [equal] + side(aligned[position+1:], x1, 1)
        rendered = "".join(g["ch"] for g in visual)
        # Reject prose glued to the expression and cases without two operands.
        if not (re.search(r"\d", rendered) and len(rendered) >= 3 and not rendered.startswith("=")
                and not rendered.endswith("=") and not re.search(r"[a-zA-Z]{3,}", rendered)):
            continue
        stored = "".join(g["ch"] for g in sorted(visual, key=lambda g: g["i"]))
        if rendered != stored:
            yield Expression(page, bounds(g["bbox"] for g in visual),
                             tuple(sorted(g["i"] for g in visual)), "equation")


def inspect(pdf_bytes, pages=None):
    """Detector candidates on every page, or only the given 1-based pages."""
    content = marked_glyphs(pdf_bytes, pages)
    tags = tagged_text(PdfReader(BytesIO(pdf_bytes)))
    tagged = defaultdict(list)
    for tag in tags:
        if tag.alt and tag.alt.strip(" \x00"):
            by_page = defaultdict(set)
            for mark in tag.marks:
                by_page[mark[0]].update(content.marked_indices.get(mark, ()))
            for page, indices in by_page.items():
                tagged[page].append((indices, tag.alt.casefold()))
    detected = []
    for page, glyphs in content.glyphs.items():
        claimed, seen = set(), set()
        fractions = fraction_candidates(page, glyphs, content.lines[page])
        exponents = power_candidates(page, glyphs)
        roots = root_candidates(page, glyphs)
        equations = equation_candidates(page, glyphs)
        for expr in (*fractions, *exponents, *roots, *equations):
            if expr.glyph_ids in seen or (expr.kind == "exponent" and claimed.intersection(expr.glyph_ids)):
                continue
            seen.add(expr.glyph_ids)
            claimed.update(expr.glyph_ids)
            members = set(expr.glyph_ids)
            separator = {"fraction": "/", "exponent": "^"}.get(expr.kind)
            if separator and any(g["ch"] == separator and contains_center(expr.box, g["bbox"]) for g in glyphs):
                continue
            marker = {
                "fraction": r"\bover\b|fraction|\d\s*/\s*\d",
                "exponent": r"power|squared|cubed|superscript|exponent",
                "root": r"root|radical",
                "equation": r"equation|equal|=",
            }[expr.kind]
            expr.alt = any(members <= indices or (members & indices and re.search(marker, speech))
                           for indices, speech in tagged[page])
            detected.append(expr)
    return sorted(detected, key=lambda e: (e.page, -e.box[3], e.box[0]))


def sample_expressions(doc, detected):
    rng = random.Random("20261222:" + doc)
    flagged = [expr for expr in detected if not expr.alt]
    chosen = []
    # Always check the rare flagged kinds before sampling the common ones.
    for kind in ("root", "equation", "exponent", "fraction"):
        group = [expr for expr in flagged if expr.kind == kind]
        if group:
            chosen.append(rng.choice(group))
    others = [expr for expr in flagged if expr not in chosen]
    chosen.extend(rng.sample(others, min(10-len(chosen), len(others))))
    if len(chosen) < 10:
        tagged = [expr for expr in detected if expr.alt]
        chosen.extend(rng.sample(tagged, min(10-len(chosen), len(tagged))))
    return sorted(chosen, key=lambda e: (e.page, -e.box[3], e.box[0]))


def thumbnail(pdf, expr, max_size):
    page = pdf[expr.page - 1]
    bitmap = page.render(scale=3)
    try:
        mapper = bitmap.get_posconv(page)
        x0, y0, x1, y1 = expr.box
        left_padding = 12 if expr.kind == "exponent" else 3
        points = [mapper.to_bitmap(x, y) for x in (x0-left_padding, x1+3) for y in (y0-3, y1+3)]
        xs, ys = zip(*points, strict=True)
        crop = bitmap.to_pil().crop((min(xs), min(ys), max(xs), max(ys)))
        return ImageOps.contain(crop, max_size)
    finally:
        bitmap.close()
        page.close()


def sheets(root, reviewed):
    width, height = 138, 100
    for start in range(0, len(reviewed), 6):
        rows = reviewed[start:start+6]
        sheet = Image.new("RGB", (width*10, height*len(rows)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (doc, examples) in enumerate(rows):
            with pdfium.PdfDocument(source_path(root, doc)) as pdf:
                for j, expr in enumerate(examples):
                    x, y = j*width, i*height
                    crop = thumbnail(pdf, expr, (width-12, height-26))
                    sheet.paste(crop, (x+(width-crop.width)//2, y+4))
                    draw.text((x+3, y+height-16), f"{doc} · {j+1} · p{expr.page} · "
                              f"{'A' if expr.alt else '-'}{expr.kind[0]}", fill="black")
                    draw.line((x, y, x+width, y), fill="#888888")
                    draw.line((x, y, x, y+height), fill="#888888")
        sheet.save(root / "audit" / f"sheet-{start//6+1}.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--sheets", action="store_true")
    args = parser.parse_args()
    directory = args.root / "audit"
    directory.mkdir(exist_ok=True)
    reviewed = []
    counts = {}
    for row in rows_from(MANIFEST):
        if row["split"].startswith("frozen_"):
            continue
        doc = row["doc"]
        path = source_path(args.root, doc)
        if not path.is_file():
            continue
        if "frozen" in {part.lower() for part in path.resolve().parts}:
            parser.error("Audit does not read frozen inputs")
        detected = inspect(path.read_bytes())
        sample = sample_expressions(doc, detected)
        by_kind = Counter(expr.kind for expr in detected if not expr.alt)
        counts[doc] = {"candidate_count": len(detected), "flagged": dict(by_kind),
                       "sample": [vars(expr) for expr in sample]}
        if len(sample) == 10:
            reviewed.append((doc, sample))
        print(doc, len(detected), dict(by_kind), len(sample), flush=True)
    (directory / "counts.json").write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    if args.sheets:
        sheets(args.root, reviewed)


if __name__ == "__main__":
    main()
