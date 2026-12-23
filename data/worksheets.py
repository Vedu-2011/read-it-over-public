"""Real worksheets: DEV-3 (practice) and FROZEN C (unseen test). Lane fh4, job 030.

    python3 -m data.worksheets fetch     download every row of data/worksheets.csv, record bytes, sha256, pages, maker
    python3 -m data.worksheets check     look for the license sentence inside each PDF (first 4 and last 2 pages)
    python3 -m data.worksheets split     split BY DOCUMENT with a fixed seed: half DEV-3, half FROZEN C
    python3 -m data.worksheets sample    40 pages from each half by a fixed seed (pages with no math stay in)
    python3 -m data.worksheets render    page pictures with a point grid, for labeling by eye

Rules written before any page was looked at (Dec 23, 2026):
- Split seed 20261231. Documents are grouped by publisher; inside each publisher they are shuffled with the
  seed and dealt alternately, the first to the side chosen by a coin from the same generator. So both halves
  get most publishers, and no document is on both sides.
- Sample seed 20261232. Each half: every page of every document is eligible (worksheets are short, the first
  page is usually the worksheet itself). Pages are drawn round-robin over documents in a seeded order, one
  page per document per round, until 40 pages. A page with no math stays in: it tests false alarms.
- FROZEN C files and labels live in ~/Hackathons/_data/forge/frozen/C. Nobody runs the engine, the finder or
  plain_ai on them until the planner orders the one scored run.
Raw PDFs never go in git. This file only reads page counts and metadata (and the license sentence in `check`).
"""
import csv
import hashlib
import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

DATA = Path.home() / "Hackathons" / "_data" / "forge"
ALL = DATA / "worksheets" / "all"
DEV3 = DATA / "worksheets" / "dev3"
FROZEN_C = DATA / "frozen" / "C"
CSV = Path(__file__).with_name("worksheets.csv")
FILES = Path(__file__).with_name("worksheets-files.csv")
UA = "Mozilla/5.0 (accessibility research; one-off download of openly licensed worksheets)"
SPLIT_SEED = 20261231
SAMPLE_SEED = 20261232
PAGES_PER_HALF = 40
SIZE_CAP = 80 * 1024 * 1024
SLOW_HOSTS = {"www.wallace.ccfaculty.org": 10, "www2.census.gov": 3}
LICENSE = re.compile(r"(creative\s*commons|cc[\s-]*by[\w\s.-]{0,12}|public\s+domain|attribution[\w\s-]{0,40}licen[cs]e)", re.I)


def rows():
    with CSV.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def file_rows():
    if not FILES.exists():
        return {}
    with FILES.open(newline="", encoding="utf-8") as f:
        return {r["doc"]: r for r in csv.DictReader(f)}


def write_files(table):
    fields = ["doc", "bytes", "sha256", "pages", "creator", "producer", "maker", "license_found", "split"]
    with FILES.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for doc in sorted(table):
            w.writerow({k: table[doc].get(k, "") for k in fields})


def maker(creator: str, producer: str) -> str:
    s = f"{creator} {producer}".lower()
    for needle, name in (("indesign", "InDesign"), ("google", "Google Docs"), ("skia", "Google Docs (Skia)"),
                         ("word", "Word"), ("texmacs", "TeXmacs"), ("xetex", "LaTeX (XeTeX)"), ("latex", "LaTeX"), ("tex", "LaTeX"), ("libreoffice", "LibreOffice"),
                         ("openoffice", "OpenOffice"), ("pages", "Apple Pages"), ("quartz", "macOS Quartz"),
                         ("acrobat pdfmaker", "Word (PDFMaker)"), ("distiller", "Acrobat Distiller"),
                         ("prince", "Prince"), ("publisher", "Publisher")):
        if needle in s:
            return name
    return "unknown"


def locate(doc: str) -> Path:
    for folder in (ALL, DEV3, FROZEN_C):
        p = folder / f"{doc}.pdf"
        if p.exists():
            return p
    return ALL / f"{doc}.pdf"


def fetch():
    import pymupdf
    ALL.mkdir(parents=True, exist_ok=True)
    table = file_rows()
    total = 0
    for row in rows():
        doc, url = row["doc"], row["url"]
        path = locate(doc)
        if not path.exists():
            host = url.split("/")[2]
            time.sleep(SLOW_HOSTS.get(host, 3))
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read()
            if not body.startswith(b"%PDF"):
                print(f"{doc}: not a PDF, skipped", file=sys.stderr)
                continue
            path.write_bytes(body)
        body = path.read_bytes()
        total += len(body)
        if total > SIZE_CAP:
            raise SystemExit(f"over the 80 MB cap at {doc}")
        with pymupdf.open(path) as pdf:
            meta = pdf.metadata or {}
            pages = len(pdf)
        rec = table.get(doc, {"doc": doc})
        rec.update(bytes=len(body), sha256=hashlib.sha256(body).hexdigest(), pages=pages,
                   creator=(meta.get("creator") or "").strip(), producer=(meta.get("producer") or "").strip())
        rec["maker"] = maker(rec["creator"], rec["producer"])
        table[doc] = rec
        print(doc, rec["bytes"], rec["pages"], rec["maker"], "|", rec["creator"], "|", rec["producer"])
    write_files(table)
    print(f"total {total / 1e6:.1f} MB")


def check():
    """Find the license sentence in the PDF itself. Rows whose license comes from the law (US government
    works) need no sentence. A row with no sentence found is left out of both halves."""
    import pymupdf
    table = file_rows()
    for row in rows():
        doc = row["doc"]
        if doc not in table:
            continue
        if row["license"].startswith("Public domain"):
            table[doc]["license_found"] = "US government work (no sentence needed)"
            continue
        found = ""
        with pymupdf.open(locate(doc)) as pdf:
            idx = list(range(min(4, len(pdf)))) + list(range(max(4, len(pdf) - 2), len(pdf)))
            for i in idx:
                text = " ".join(pdf[i].get_text().split())
                m = LICENSE.search(text)
                if m:
                    a = max(0, m.start() - 60)
                    found = f"p{i + 1}: {text[a:m.end() + 60]}"
                    break
        table[doc]["license_found"] = found or "NOT FOUND"
        print(doc, "|", table[doc]["license_found"][:160])
    write_files(table)


def split():
    table = file_rows()
    by_pub = {}
    for row in rows():
        doc = row["doc"]
        if doc not in table or table[doc].get("license_found", "NOT FOUND") == "NOT FOUND":
            if doc in table:
                table[doc]["split"] = "left_out"
            continue
        by_pub.setdefault(row["publisher"], []).append(doc)
    rng = random.Random(SPLIT_SEED)
    for pub in sorted(by_pub):
        docs = sorted(by_pub[pub])
        rng.shuffle(docs)
        first = rng.choice(["dev3", "frozen_c"])
        other = "frozen_c" if first == "dev3" else "dev3"
        for i, doc in enumerate(docs):
            table[doc]["split"] = first if i % 2 == 0 else other
    write_files(table)
    DEV3.mkdir(parents=True, exist_ok=True)
    FROZEN_C.mkdir(parents=True, exist_ok=True)
    for doc, rec in table.items():
        src = locate(doc)
        dest = {"dev3": DEV3, "frozen_c": FROZEN_C}.get(rec.get("split"))
        if dest and src.parent != dest:
            src.rename(dest / src.name)
    counts = {}
    for rec in table.values():
        counts[rec.get("split")] = counts.get(rec.get("split"), 0) + 1
    print(counts)


def sample():
    table = file_rows()
    out = {}
    for half, folder in (("dev3", DEV3), ("frozen_c", FROZEN_C)):
        docs = sorted(d for d, r in table.items() if r.get("split") == half)
        rng = random.Random(f"{SAMPLE_SEED}-{half}")
        pools = {d: rng.sample(range(1, int(table[d]["pages"]) + 1), int(table[d]["pages"])) for d in docs}
        order = docs[:]
        rng.shuffle(order)
        picked = []
        while len(picked) < PAGES_PER_HALF and any(pools.values()):
            for d in order:
                if pools[d] and len(picked) < PAGES_PER_HALF:
                    picked.append({"doc": d, "page": pools[d].pop()})
        out[half] = picked
    (DEV3 / "sample.json").write_text(json.dumps(out["dev3"], indent=0))
    (FROZEN_C / "sample.json").write_text(json.dumps(out["frozen_c"], indent=0))
    print({k: len(v) for k, v in out.items()})


def render(half: str):
    """Page pictures with a 25-point grid (labels every 50), named by sample order: 01-<doc>-p<page>.png."""
    import pymupdf
    folder = {"dev3": DEV3, "frozen_c": FROZEN_C}[half]
    pages_dir = folder / "pages"
    pages_dir.mkdir(exist_ok=True)
    for n, item in enumerate(json.loads((folder / "sample.json").read_text()), 1):
        out = pages_dir / f"{n:02d}-{item['doc']}-p{item['page']}.png"
        if out.exists():
            continue
        with pymupdf.open(folder / f"{item['doc']}.pdf") as pdf:
            page = pdf[item["page"] - 1]
            page.remove_rotation()
            w, h = page.rect.width, page.rect.height
            for x in range(0, int(w) + 1, 25):
                major = x % 50 == 0
                page.draw_line((x, 0), (x, h), color=(0.85, 0.2, 0.2), width=0.35 if major else 0.15)
                if major:
                    page.insert_text((x + 1, 7), str(x), fontsize=5.5, color=(0.85, 0.2, 0.2))
            for y in range(0, int(h) + 1, 25):
                major = y % 50 == 0
                py = h - y
                page.draw_line((0, py), (w, py), color=(0.2, 0.2, 0.85), width=0.35 if major else 0.15)
                if major:
                    page.insert_text((1, py - 1), str(y), fontsize=5.5, color=(0.2, 0.2, 0.85))
            page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(out)
        print(out.name)


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"fetch": fetch, "check": check, "split": split, "sample": sample}.get(cmd, lambda: render(sys.argv[2]))()
