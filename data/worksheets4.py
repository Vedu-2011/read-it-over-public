"""DEV-4: fresh worksheets, labeled before the engine ever sees them. Lane fh9, job 030.

    python3 -m data.worksheets4 fetch     download every row of data/worksheets4.csv (robots checked), record bytes,
                                          sha256, pages, creator, producer, maker program
    python3 -m data.worksheets4 check     look for the license sentence inside each PDF (first 4 and last 2 pages)
    python3 -m data.worksheets4 sample    about 40 pages by a fixed seed (pages with no math stay in)
    python3 -m data.worksheets4 render    page pictures with a point grid, for labeling by eye

Rules written down before any page was picked (Dec 23, 2026):
- Makers: none of the publishers or documents in data/worksheets-files.csv / data/worksheets.csv (DEV-3 and
  FROZEN C, both sides), and none of the state-test publishers of FROZEN A/B. At most 2 documents per maker.
- Sample seed 20261241. Every page of every document is eligible. Each document's pages are shuffled with
  random.Random("20261241-dev4"), the document order is shuffled with the same generator, and pages are drawn
  round-robin, one page per document per round, until 40 pages. A page with no math stays in: it tests false
  alarms. This is the same rule as DEV-3 (data/worksheets.py sample) with a new seed.
- This file only touches ~/Hackathons/_data/forge/worksheets4. It refuses any path with "frozen" in it.
Raw PDFs never go in git.
"""
import csv
import hashlib
import json
import random
import re
import sys
import time
import urllib.request
import urllib.robotparser
from pathlib import Path

WS4 = Path.home() / "Hackathons" / "_data" / "forge" / "worksheets4"
CSV = Path(__file__).with_name("worksheets4.csv")
FILES = Path(__file__).with_name("worksheets4-files.csv")
UA = "Mozilla/5.0 (accessibility research; one-off download of openly licensed worksheets)"
SAMPLE_SEED = 20261241
PAGES = 40
SIZE_CAP = 120 * 1024 * 1024
LICENSE = re.compile(r"(creative\s*commons|cc[\s-]*by[\w\s.-]{0,12}|public\s+domain|open\s+government\s+licen[cs]e"
                     r"|attribution[\w\s-]{0,40}licen[cs]e)", re.I)
FIELDS = ["doc", "publisher", "url", "license", "bytes", "sha256", "pages", "creator", "producer", "maker",
          "license_found"]


def safe(path: Path) -> Path:
    resolved = path.resolve()
    if "frozen" in str(resolved).lower() or WS4.resolve() not in (resolved, *resolved.parents):
        raise SystemExit(f"refusing a path outside worksheets4: {path}")
    return path


def rows():
    with CSV.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def file_rows():
    if not FILES.exists():
        return {}
    with FILES.open(newline="", encoding="utf-8") as f:
        return {r["doc"]: r for r in csv.DictReader(f)}


def write_files(table):
    with FILES.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for doc in sorted(table):
            w.writerow({k: table[doc].get(k, "") for k in FIELDS})


def maker(creator: str, producer: str) -> str:
    s = f"{creator} {producer}".lower()
    for needle, name in (("indesign", "InDesign"), ("google", "Google Docs"), ("skia", "Google Docs (Skia)"),
                         ("word", "Word"), ("texmacs", "TeXmacs"), ("xetex", "LaTeX"), ("latex", "LaTeX"),
                         ("tex", "LaTeX"), ("libreoffice", "LibreOffice"), ("openoffice", "OpenOffice"),
                         ("powerpoint", "PowerPoint"), ("pages", "Apple Pages"), ("quartz", "macOS Quartz"),
                         ("acrobat pdfmaker", "Word (PDFMaker)"), ("prince", "Prince"), ("publisher", "Publisher")):
        if needle in s:
            return name
    return "unknown"


def pdf_path(doc: str) -> Path:
    return safe(WS4 / f"{doc}.pdf")


def allowed(url: str) -> bool:
    parts = url.split("/")
    robots = urllib.robotparser.RobotFileParser(f"{parts[0]}//{parts[2]}/robots.txt")
    try:
        robots.read()
    except OSError:
        return False
    return robots.can_fetch(UA, url)


def fetch():
    import pymupdf
    WS4.mkdir(parents=True, exist_ok=True)
    table = file_rows()
    total = 0
    for row in rows():
        doc, url = row["doc"], row["url"]
        path = pdf_path(doc)
        if not path.exists():
            if not allowed(url):
                print(f"{doc}: robots rules say no, skipped", file=sys.stderr)
                continue
            time.sleep(3)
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
            raise SystemExit(f"over the size cap at {doc}")
        with pymupdf.open(path) as pdf:
            meta = pdf.metadata or {}
            pages = len(pdf)
        rec = table.get(doc, {"doc": doc})
        rec.update(publisher=row["publisher"], url=url, license=row["license"], bytes=len(body),
                   sha256=hashlib.sha256(body).hexdigest(), pages=pages,
                   creator=(meta.get("creator") or "").strip(), producer=(meta.get("producer") or "").strip())
        rec["maker"] = maker(rec["creator"], rec["producer"])
        table[doc] = rec
        print(doc, rec["bytes"], rec["pages"], rec["maker"], "|", rec["creator"], "|", rec["producer"])
    write_files(table)
    print(f"total {total / 1e6:.1f} MB")


def check():
    """The license sentence must be inside the PDF itself (first 4 or last 2 pages)."""
    import pymupdf
    table = file_rows()
    for doc in sorted(table):
        found = ""
        with pymupdf.open(pdf_path(doc)) as pdf:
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


def sample():
    table = file_rows()
    docs = sorted(d for d, r in table.items() if r.get("license_found", "NOT FOUND") != "NOT FOUND")
    rng = random.Random(f"{SAMPLE_SEED}-dev4")
    pools = {d: rng.sample(range(1, int(table[d]["pages"]) + 1), int(table[d]["pages"])) for d in docs}
    order = docs[:]
    rng.shuffle(order)
    picked = []
    while len(picked) < PAGES and any(pools.values()):
        for d in order:
            if pools[d] and len(picked) < PAGES:
                picked.append({"doc": d, "page": pools[d].pop()})
    safe(WS4 / "sample.json").write_text(json.dumps(picked, indent=0))
    print(len(picked), "pages from", len(docs), "documents")


def render():
    """Page pictures with a 25-point grid (labels every 50), named by sample order: 01-<doc>-p<page>.png."""
    import pymupdf
    pages_dir = safe(WS4 / "pages")
    pages_dir.mkdir(exist_ok=True)
    for n, item in enumerate(json.loads((WS4 / "sample.json").read_text()), 1):
        out = pages_dir / f"{n:02d}-{item['doc']}-p{item['page']}.png"
        if out.exists():
            continue
        with pymupdf.open(pdf_path(item["doc"])) as pdf:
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
    {"fetch": fetch, "check": check, "sample": sample, "render": render}[sys.argv[1]]()
