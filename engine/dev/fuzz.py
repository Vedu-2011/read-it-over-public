"""Dev-only fuzz: throw made-up pages and every TRAIN/DEV page at read() and fix(); no crash, no slow page, same pixels.

    .venv/bin/python -m engine.dev.fuzz --pages 2000 --real --pixels ma2022g5 ny2023g4 ... --out docs/evidence/fuzz-040.json

Made-up pages come in four kinds, a quarter each: synth pages (engine/dev/synth.py), worksheet pages
(engine/dev/worksheet.py), random pages (random text, paths, transforms, clipping, forms that draw themselves, missing
resources, inline images) and mutated pages (a synth or worksheet page whose drawing commands were deleted, repeated,
swapped or changed at random). Each page goes through read() and fix(); the time is both together. Frozen files are
never opened. Pixels: fix() a whole file and compare every page with PDFium (engine/dev/compare_pixels.py).
"""
from __future__ import annotations

import argparse
import io
import json
import random
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject

from bench.score import frozen_path
from engine import read
from engine.fix import fix
from engine.glyphs import read_pages
from engine.reader import STOPPED

from .synth import _font_obj, make_document
from .worksheet import make_worksheet

DATA = Path.home() / "Hackathons/_data/forge"
SLOW = 2.0                     # seconds: no page may take longer than this (read + fix)
KINDS = ("synth", "worksheet", "random", "mutated")
CHARS = "0123456789xyznab+-=()/.,^%$<>?! " + "\u00d7\u00f7\u00b1\u00b0\u00bd\u00bc\u00b2\u00b3"
FONTS = ("Helvetica", "Times-Italic", "Symbol")


def _num(r: random.Random) -> bytes:
    pick = r.random()
    if pick < 0.03:
        return r.choice([b"0", b"-0", b"1e5", b"99999999", b"-99999", b".", b"-", b"0.0000001"])
    return b"%.2f" % r.uniform(-50, 700)


def _text_op(r: random.Random) -> bytes:
    s = "".join(r.choice(CHARS) for _ in range(r.randint(1, 14)))
    body = s.encode("cp1252", "replace").replace(b"\\", b"").replace(b"(", b"[").replace(b")", b"]")
    font = b"/F%d %.1f Tf " % (r.randrange(4), r.choice([0, 0.5, 4, 9, 12, 18, 40]))
    extra = b""
    if r.random() < 0.3:
        extra += b"%d Tr " % r.randrange(8)
    if r.random() < 0.3:
        extra += b"%s Ts " % _num(r)
    if r.random() < 0.2:
        extra += b"%d Tz " % r.choice([0, 50, 100, 200])
    if r.random() < 0.3:
        place = b"%.2f %.2f %.2f %.2f %s %s Tm " % (r.uniform(-2, 2), r.uniform(-1, 1), r.uniform(-1, 1),
                                                   r.uniform(-2, 2), _num(r), _num(r))
    else:
        place = b"%s %s Td " % (_num(r), _num(r))
    show = r.random()
    if show < 0.6:
        draw = b"(%s) Tj" % body
    elif show < 0.85:
        parts = b" ".join(b"(%s) %d" % (body[k:k + 2], r.randint(-900, 900)) for k in range(0, len(body), 2))
        draw = b"[%s] TJ" % parts
    else:
        draw = b"12 TL (%s) ' (%s) Tj T*" % (body, body[::-1])
    return b"BT " + font + extra + place + draw + b" ET"


def _path_op(r: random.Random) -> bytes:
    pick = r.random()
    if pick < 0.3:
        shape = b"%s %s %s %s re" % (_num(r), _num(r), _num(r), _num(r))
    else:
        pts = [b"%s %s m" % (_num(r), _num(r))]
        for _ in range(r.randint(1, 12)):
            if r.random() < 0.2:
                pts.append(b"%s %s %s %s %s %s c" % tuple(_num(r) for _ in range(6)))
            else:
                pts.append(b"%s %s l" % (_num(r), _num(r)))
        if r.random() < 0.3:
            pts.append(b"h")
        shape = b" ".join(pts)
    paint = r.choice([b"S", b"f", b"B", b"n", b"f*", b"s", b"b*", b"W n"])
    pen = b"%.2f w " % r.choice([0, 0.25, 0.6, 1, 3, 20]) if r.random() < 0.5 else b""
    return pen + shape + b" " + paint


def _random_ops(r: random.Random) -> list[bytes]:
    ops = []
    depth = 0
    for _ in range(r.randint(20, 400)):
        pick = r.random()
        if pick < 0.4:
            ops.append(_text_op(r))
        elif pick < 0.7:
            ops.append(_path_op(r))
        elif pick < 0.78:
            ops.append(b"q")
            depth += 1
        elif pick < 0.85:
            ops.append(b"Q")              # may go below zero on purpose: an unbalanced Q
            depth -= 1
        elif pick < 0.9:
            ops.append(b"%.2f %.2f %.2f %.2f %s %s cm" % (r.choice([0, 1, -1, 0.5, 2]), r.uniform(-1, 1),
                                                         r.uniform(-1, 1), r.choice([0, 1, -1, 0.5, 2]),
                                                         _num(r), _num(r)))
        elif pick < 0.95:
            ops.append(b"/%s Do" % r.choice([b"Fm0", b"Fm1", b"Im0", b"Missing"]))
        elif pick < 0.97:
            ops.append(b"BI /W 2 /H 2 /CS /G /BPC 8 ID \x00\xff\x00\xff EI")
        else:
            ops.append(r.choice([b"/GS0 gs", b"[3 2] 0 d", b"0.5 g", b"1 0 0 rg", b"/P <</MCID 0>> BDC", b"EMC"]))
    return ops


def _mutate(content: bytes, r: random.Random) -> bytes:
    toks = content.split()
    for _ in range(r.randint(1, 12)):
        if not toks:
            break
        k = r.randrange(len(toks))
        pick = r.random()
        if pick < 0.3:
            del toks[k]
        elif pick < 0.5:
            toks.insert(k, toks[r.randrange(len(toks))])
        elif pick < 0.7:
            j = r.randrange(len(toks))
            toks[k], toks[j] = toks[j], toks[k]
        elif pick < 0.9 and toks[k][:1].isdigit():
            toks[k] = _num(r)
        else:
            toks.insert(k, r.choice([b"Q", b"q", b"ET", b"BT", b"Tj", b"re", b"cm", b"/F1", b"(", b")", b"[", b"]"]))
    return b" ".join(toks)


def _page_pdf(ops: list[bytes] | bytes, self_form: bool) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    fonts = DictionaryObject({NameObject(f"/F{k}"): _font_obj(writer, base) for k, base in enumerate(FONTS)})
    fonts[NameObject("/F3")] = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                                NameObject("/Subtype"): NameObject("/Type1"),
                                                NameObject("/BaseFont"): NameObject("/Helvetica")})
    image = DecodedStreamObject()
    image.set_data(b"\x00\xff\x00\xff")
    for key, value in (("/Type", NameObject("/XObject")), ("/Subtype", NameObject("/Image")),
                       ("/Width", NumberObject(2)), ("/Height", NumberObject(2)),
                       ("/ColorSpace", NameObject("/DeviceGray")), ("/BitsPerComponent", NumberObject(8))):
        image[NameObject(key)] = value
    xobjects = DictionaryObject({NameObject("/Im0"): writer._add_object(image)})
    resources = DictionaryObject({NameObject("/Font"): fonts, NameObject("/XObject"): xobjects})
    for name, body in (("/Fm0", b"BT /F0 12 Tf 10 10 Td (x = 3) Tj ET 0 0 m 40 0 l S"),
                       ("/Fm1", b"q 0.5 0 0 0.5 20 20 cm /Fm1 Do Q BT /F1 9 Tf 0 0 Td (y) Tj ET")):
        form = DecodedStreamObject()
        form.set_data(body)
        form[NameObject("/Type")] = NameObject("/XObject")
        form[NameObject("/Subtype")] = NameObject("/Form")
        form[NameObject("/BBox")] = ArrayObject([FloatObject(0), FloatObject(0), FloatObject(200), FloatObject(200)])
        form[NameObject("/Resources")] = resources if self_form else DictionaryObject({NameObject("/Font"): fonts})
        xobjects[NameObject(name)] = writer._add_object(form)
    page[NameObject("/Resources")] = resources
    stream = DecodedStreamObject()
    stream.set_data(ops if isinstance(ops, bytes) else b"\n".join(ops))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _content(pdf: bytes) -> bytes:
    from pypdf import PdfReader
    return PdfReader(io.BytesIO(pdf)).pages[0].get_contents().get_data()


def made_up(k: int) -> tuple[str, bytes]:
    kind = KINDS[k % len(KINDS)]
    seed = 40_000 + k
    r = random.Random(f"fuzz-{seed}")
    if kind == "synth":
        return kind, make_document(seed)[0]
    if kind == "worksheet":
        return kind, make_worksheet(seed)[0]
    if kind == "random":
        return kind, _page_pdf(_random_ops(r), self_form=r.random() < 0.5)
    base = make_document(seed)[0] if r.random() < 0.5 else make_worksheet(seed)[0]
    return kind, _page_pdf(_mutate(_content(base), r), self_form=r.random() < 0.5)


def _run(pdf: bytes, doc: str, pages=None) -> tuple[float, int, str | None]:
    t0 = time.process_time()
    try:
        readings = read(pdf, doc, pages)
        if pages is None:
            fix(pdf, readings)
    except Exception:  # noqa: BLE001 (the point of a fuzz run is to catch and list every crash)
        return time.process_time() - t0, 0, traceback.format_exc(limit=6)
    caught = [p for r in readings for p in r["problems"] if STOPPED in p]          # read() turned these into "Can't tell"; still a crash here
    return time.process_time() - t0, len(readings), caught[0] if caught else None


def _one_made_up(k: int) -> tuple[int, str, float, str | None]:
    kind, pdf = made_up(k)
    took, _, err = _run(pdf, f"fz{k}")
    return k, kind, took, err


def fuzz_made_up(n: int, jobs: int = 1) -> dict:
    crashes, slow, times, kinds = [], [], [], {k: 0 for k in KINDS}
    with ProcessPoolExecutor(jobs) as pool:
        for k, kind, took, err in pool.map(_one_made_up, range(n), chunksize=25):
            kinds[kind] += 1
            times.append(took)
            if err:
                crashes.append({"page": k, "kind": kind, "error": err})
            if took > SLOW:
                slow.append({"page": k, "kind": kind, "seconds": round(took, 2)})
    times.sort()
    return {"pages": n, "kinds": kinds, "crashes": crashes, "slow": slow,
            "max_seconds": round(times[-1], 3), "median_seconds": round(times[len(times) // 2], 3)}


def real_files() -> list[Path]:
    return [p for p in sorted(DATA.glob("*.pdf")) if not frozen_path(p)]


def _one_file(path: Path, most: int | None = None) -> dict:
    """Every page of a file alone, then the whole file with fix(). most: only that many pages, spread over the file."""
    pdf, crashes, slow, worst = path.read_bytes(), [], [], (0.0, "")
    count = len(read_pages(pdf))
    numbers = list(range(1, count + 1))
    if most and count > most:
        numbers = sorted({1 + k * (count - 1) // (most - 1) for k in range(most)})
        writer, source = PdfWriter(), PdfReader(io.BytesIO(pdf))
        for n in numbers:
            writer.add_page(source.pages[n - 1])
        out = io.BytesIO()
        writer.write(out)
        pdf = out.getvalue()
    for k, n in enumerate(numbers, 1):
        took, _, err = _run(pdf, path.stem, [k])
        if err:
            crashes.append({"doc": path.stem, "page": n, "error": err})
        if took > SLOW:
            slow.append({"doc": path.stem, "page": n, "seconds": round(took, 2)})
        worst = max(worst, (took, f"{path.stem} p{n}"))
    took, _, err = _run(pdf, path.stem)       # whole file: read + fix
    if err:
        crashes.append({"doc": path.stem, "page": "whole file", "error": err})
    return {"pages": len(numbers), "crashes": crashes, "slow": slow, "worst": worst, "whole": (took / len(numbers), path.stem)}


def fuzz_files(paths: list[Path], jobs: int = 1, most: int | None = None) -> dict:
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(_one_file, paths, [most] * len(paths)))
    worst, whole = max(r["worst"] for r in rows), max(r["whole"] for r in rows)
    return {"files": len(paths), "pages": sum(r["pages"] for r in rows), "crashes": [c for r in rows for c in r["crashes"]],
            "slow": [c for r in rows for c in r["slow"]], "max_page_seconds": round(worst[0], 3), "max_page": worst[1],
            "max_whole_file_seconds_per_page": round(whole[0], 3), "max_whole_file": whole[1]}


def pixels(docs: list[str]) -> list[dict]:
    from .compare_pixels import compare
    out = []
    for doc in docs:
        path = DATA / f"{doc}.pdf"
        if frozen_path(path):
            raise SystemExit(f"{doc} is frozen; pick a TRAIN or DEV file")
        pdf = path.read_bytes()
        fixed, report = fix(pdf, read(pdf, doc))
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.pdf", Path(tmp) / "b.pdf"
            a.write_bytes(pdf)
            b.write_bytes(fixed)
            got = compare(str(a), str(b))
        out.append({"doc": doc, "same": got["same"], "pages": len(read_pages(pdf)),
                    "formulas_written": len(report["formulas_written"]), "renderer": "PDFium (pypdfium2), 150 dpi"})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=2000)
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--pixels", nargs="*", default=[])
    ap.add_argument("--worksheets", type=int, default=0, help="up to this many pages of every DEV-3 practice worksheet")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out")
    a = ap.parse_args()
    result = {"slow_limit_seconds": SLOW, "clock": "processor seconds"}
    if a.pages:
        result["made_up"] = fuzz_made_up(a.pages, a.jobs)
        print("made-up:", {k: v for k, v in result["made_up"].items() if k not in ("crashes", "slow")},
              "crashes", len(result["made_up"]["crashes"]), "slow", len(result["made_up"]["slow"]))
    if a.real:
        result["real"] = fuzz_files(real_files(), a.jobs)
        print("real:", {k: v for k, v in result["real"].items() if k not in ("crashes", "slow")},
              "crashes", len(result["real"]["crashes"]), "slow", len(result["real"]["slow"]))
    if a.worksheets:
        files = [p for p in sorted((DATA / "worksheets" / "dev3").glob("*.pdf")) if not frozen_path(p)]
        result["worksheets"] = fuzz_files(files, a.jobs, a.worksheets)
        print("worksheets:", {k: v for k, v in result["worksheets"].items() if k not in ("crashes", "slow")},
              "crashes", len(result["worksheets"]["crashes"]), "slow", len(result["worksheets"]["slow"]))
    if a.pixels:
        result["pixels"] = pixels(a.pixels)
        for p in result["pixels"]:
            print("pixels:", p)
    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
