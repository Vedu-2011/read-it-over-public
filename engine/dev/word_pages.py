"""Dev-only: made-up pages in the style of Word's equations, to hunt for a wrong reading marked sure (fh4 job 060).

    .venv/bin/python -m engine.dev.word_pages --pages 40 --out /tmp/word-pages

Each page uses a real Cambria Math font cut down by Word (taken from the DEV-4 practice files, never a frozen file) and
writes random sums, expressions and equations with it. Every page is made twice with the same drawings:
  honest: the text map gives each glyph its true character;
  word:   the text map lies the way Word's does: math letters twice, sometimes the wrong letter, sometimes the wrong digit.
The engine reads both. A sure reading on the "word" page that differs from the honest page's reading in the same place
is a WRONG reading marked sure. Every letter on these pages is a variable, so a sure reading that says two or more
letters as one word ("five no") is wrong too, on either page; those are counted as letters_as_word. The word pages are also drawn to PNG with numbered boxes for a person to check.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from bench.score import frozen_path
from engine import read
from engine.fontfile import _tables
from engine.wordmath import KNOWN, _drawing_bytes, fingerprint

SOURCES = ("wmcs-algebra", "wmcs-integers", "kpu-fractions", "kpu-decimals")
PLAIN = {ch: number for number, (ch, _) in KNOWN.items()}
ITALIC = {chr(0x1D44E + k): chr(0x61 + k) for k in range(26)} | {"\u210e": "h"}
WIDTH, HEIGHT = 612, 792


def _fonts(folder: Path) -> list[tuple[str, bytes, dict[int, str]]]:
    """(source, font file, glyph number -> character) for every Word Cambria Math font with known drawings in it."""
    out, seen = [], set()
    for doc in SOURCES:
        path = folder / f"{doc}.pdf"
        if not path.exists() or frozen_path(path) or "frozen" in str(path).lower():
            continue
        for page in PdfReader(str(path)).pages:
            fonts = ((page.get("/Resources") or {}).get_object().get("/Font") or {})
            for font in fonts.get_object().values():
                font = font.get_object()
                if str(font.get("/Subtype")) != "/Type0" or "CambriaMath" not in str(font.get("/BaseFont")):
                    continue
                data = font["/DescendantFonts"][0].get_object()["/FontDescriptor"].get_object()["/FontFile2"].get_object().get_data()
                if data in seen:
                    continue
                seen.add(data)
                tables = _tables(data)
                have = {n: ch for n, (ch, prints) in KNOWN.items()
                        if fingerprint(_drawing_bytes(tables, n)) in prints}
                if sum(ch.isdigit() for ch in have.values()) >= 3 and len(have) >= 12:
                    out.append((doc, data, have))
    return out


def _widths(data: bytes) -> dict[int, int]:
    tables = _tables(data)
    units = int.from_bytes(tables[b"head"][18:20], "big")
    count = int.from_bytes(tables[b"hhea"][34:36], "big")
    hmtx = tables[b"hmtx"]
    advance = [int.from_bytes(hmtx[4 * k:4 * k + 2], "big") for k in range(count)]
    return {g: round(1000 * advance[min(g, count - 1)] / units) for g in range(int.from_bytes(tables[b"maxp"][4:6], "big"))}


def _expression(rng: random.Random, have: dict[int, str]) -> list[tuple[str, bool]]:
    """A random line of math as (character, raised) pairs, using only characters this font draws."""
    chars = set(have.values())
    digits = [d for d in "0123456789" if d in chars] or ["1"]
    bold = sorted(c for c in chars if 0x1D7CE <= ord(c) <= 0x1D7D7)       # sorted: the same pages for the same seed
    letters = sorted(c for c in chars if c in ITALIC)
    signs = [s for s in "+\u2212" if s in chars] or ["+"]

    def number() -> list[tuple[str, bool]]:
        pool = bold if bold and rng.random() < 0.2 else digits
        return [(rng.choice(pool), False) for _ in range(rng.choice((1, 1, 2)))]

    def term() -> list[tuple[str, bool]]:
        out = number() if rng.random() < 0.7 or not letters else []
        if letters and (not out or rng.random() < 0.6):
            for _ in range(rng.choice((1, 1, 2))):
                out.append((rng.choice(letters), False))
                if rng.random() < 0.25:
                    out.append((rng.choice([d for d in digits if d not in "01"] or digits), True))
        return out

    def side() -> list[tuple[str, bool]]:
        out = term()
        for _ in range(rng.choice((0, 1, 1, 2))):
            out += [(rng.choice(signs), False)]
            if "(" in chars and ")" in chars and rng.random() < 0.3:
                out += [("(", False)] + term() + [(rng.choice(signs), False)] + term() + [(")", False)]
            else:
                out += term()
        return out

    line = side()
    if "=" in chars and rng.random() < 0.6:
        line += [("=", False)] + side()
    return line


# every word a sure reading of these pages may hold. Anything else of two letters or more is letters said as one word
# ("5𝑛𝑜 − 6" said "five no minus six"): wrong, because every letter on these pages is a variable.
SAID = set("""zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen
eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million plus minus equals open close
parenthesis to the power of end squared cubed times negative""".split())


def _letters_as_word(speech: str) -> list[str]:
    return [w for w in speech.split() if len(w) >= 2 and w.isalpha() and w not in SAID]


def _lie(rng: random.Random, ch: str, letters: list[str]) -> str:
    """What Word's map might say for this character."""
    if ch in ITALIC:
        if rng.random() < 0.25:
            ch = rng.choice(letters)
        return ch * 2
    if ch.isdigit() and rng.random() < 0.3:
        return str((int(ch) + rng.randint(1, 9)) % 10) if 0x30 <= ord(ch) <= 0x39 else chr(0x1D7CE + rng.randint(0, 9))
    return ch


def _cmap(mapping: dict[int, str]) -> bytes:
    lines = [b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
             b"1 begincodespacerange <0000> <FFFF> endcodespacerange", f"{len(mapping)} beginbfchar".encode()]
    lines += [f"<{c:04X}> <{t.encode('utf-16-be').hex().upper()}>".encode() for c, t in sorted(mapping.items())]
    lines += [b"endbfchar", b"endcmap CMapName currentdict /CMap defineresource pop end end"]
    return b"\n".join(lines)


def _pdf(data: bytes, lines: list[list[tuple[str, bool]]], numbers: dict[str, int], says: dict[int, str]) -> bytes:
    from tests.engine.pdfmaker import _stream
    widths = _widths(data)
    w = PdfWriter()
    used = sorted({numbers[c] for line in lines for c, _ in line})
    descriptor = DictionaryObject({NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/FontName"): NameObject("/ABCDEF+CambriaMath"),
                                   NameObject("/Flags"): NumberObject(4), NameObject("/Ascent"): NumberObject(950),
                                   NameObject("/Descent"): NumberObject(-222), NameObject("/FontFile2"): _stream(w, data)})
    w_array = ArrayObject()
    for g in used:
        w_array += [NumberObject(g), ArrayObject([NumberObject(widths[g])])]
    inner = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
                              NameObject("/BaseFont"): NameObject("/ABCDEF+CambriaMath"), NameObject("/W"): w_array,
                              NameObject("/FontDescriptor"): w._add_object(descriptor), NameObject("/CIDToGIDMap"): NameObject("/Identity"),
                              NameObject("/CIDSystemInfo"): DictionaryObject({NameObject("/Registry"): NameObject("/Adobe"),
                                                                             NameObject("/Ordering"): NameObject("/Identity"),
                                                                             NameObject("/Supplement"): NumberObject(0)})})
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
                             NameObject("/BaseFont"): NameObject("/ABCDEF+CambriaMath"), NameObject("/Encoding"): NameObject("/Identity-H"),
                             NameObject("/DescendantFonts"): ArrayObject([w._add_object(inner)]),
                             NameObject("/ToUnicode"): _stream(w, _cmap({g: says[g] for g in used}))})
    ops, y = [], 720
    for line in lines:
        x = 90.0
        for ch, raised in line:
            g, size = numbers[ch], 8 if raised else 11
            gap = 2.5 if ch in "+\u2212=" else 0
            x += gap
            ops.append(f"BT /F1 {size} Tf {x:.2f} {y + (4 if raised else 0)} Td <{g:04X}> Tj ET")
            x += widths[g] * size / 1000 + gap
        y -= 44
    page = w.add_blank_page(WIDTH, HEIGHT)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): w._add_object(font)})})
    page[NameObject("/Contents")] = _stream(w, "\n".join(ops).encode())
    import io
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def _draw(pdf: bytes, readings: list[dict], path: Path) -> None:
    import pypdfium2
    from PIL import ImageDraw
    image = pypdfium2.PdfDocument(pdf)[0].render(scale=2).to_pil()
    pen = ImageDraw.Draw(image)
    for k, r in enumerate(readings):
        x0, b0, x1, b1 = r["bbox"]                                    # PDF points, y up
        x0, x1, y0, y1 = 2 * x0, 2 * x1, 2 * (HEIGHT - b1), 2 * (HEIGHT - b0)
        pen.rectangle((x0, y0, x1, y1), outline="red")
        pen.text((x1 + 4, y0), str(k), fill="blue")
    image.save(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=40)
    ap.add_argument("--seed", type=int, default=60)
    ap.add_argument("--out", default="/tmp/word-pages")
    ap.add_argument("--folder", default=str(Path.home() / "Hackathons" / "_data" / "forge" / "worksheets4"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fonts = _fonts(Path(a.folder))
    rng = random.Random(a.seed)
    summary = {"fonts": [(doc, len(have)) for doc, _, have in fonts], "pages": 0, "word_ok": 0, "honest_ok": 0,
               "wrong_ok": [], "word_ok_not_in_honest": 0, "letters_as_word": []}
    for k in range(a.pages):
        doc, data, have = fonts[k % len(fonts)]
        numbers = {ch: n for n, ch in have.items()}
        letters = [c for c in numbers if c in ITALIC]
        lines = [_expression(rng, have) for _ in range(14)]
        honest = {n: ch for n, ch in have.items()}
        word = {n: _lie(rng, ch, letters) for n, ch in have.items()}
        sure = {}
        for kind, says in (("honest", honest), ("word", word)):
            pdf = _pdf(data, lines, numbers, says)
            (out / f"p{k:03d}-{kind}.pdf").write_bytes(pdf)
            sure[kind] = [r for r in read(pdf, f"p{k:03d}-{kind}") if r["status"] == "ok"]
        truth = {tuple(round(v) for v in r["bbox"]): r["speech"] for r in sure["honest"]}
        summary["pages"] += 1
        summary["honest_ok"] += len(sure["honest"])
        summary["word_ok"] += len(sure["word"])
        listing = []
        for kind in ("honest", "word"):
            summary["letters_as_word"] += [{"page": k, "kind": kind, "said": r["speech"]} for r in sure[kind]
                                           if _letters_as_word(r["speech"])]
        for n, r in enumerate(sure["word"]):
            key = tuple(round(v) for v in r["bbox"])
            right = truth.get(key)
            if right is None:
                summary["word_ok_not_in_honest"] += 1
            elif right != r["speech"]:
                summary["wrong_ok"].append({"page": k, "word": r["speech"], "honest": right})
            listing.append(f"{n}\t{r['speech']}")
        (out / f"p{k:03d}-word.txt").write_text("\n".join(listing) + "\n")
        (out / f"p{k:03d}-truth.txt").write_text("\n".join("".join(ITALIC.get(c, c) + ("^" if up else "") for c, up in line)
                                                           for line in lines) + "\n")
        if k < 10:
            _draw((out / f"p{k:03d}-word.pdf").read_bytes(), sure["word"], out / f"p{k:03d}-word.png")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({**summary, "wrong_ok": len(summary["wrong_ok"]), "letters_as_word": len(summary["letters_as_word"])},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
