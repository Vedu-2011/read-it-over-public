"""The final test, end to end, for bench/run_frozen.py: inputs -> engine -> scores, for the sets A, B and C.

How it is laid out under ROOT (~/Hackathons/_data/forge):
  A  frozen/ma2025g*.pdf                 labels: the publisher's own Alt text inside the PDFs (data/labels_ma.py)
  B  frozen/<doc>.pdf                    labels: labels/frozen_b/final.jsonl (or --labels-b FILE), AI labels
  C  frozen/C/<doc>.pdf                  labels: frozen/C/labels/final.jsonl, AI labels
`rehearsal` builds the same layout from PRACTICE files in a temporary folder, so everything but the data can be tried.
Nothing here prints a label, a reading or page text: only names of sets and documents, and numbers.
"""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import shutil
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader

from bench import score as scorer
from bench.same_height import with_same_height
from bench.worksheets_report import add, counts, intervals, outcomes
from data.fetch import MANIFEST, ROOT
from data.labels_ma import extract_document
from data.worksheets import DEV3
from engine.reader import STOPPED, read

REPO = Path(__file__).resolve().parents[1]
STYLE = "over"          # the labels say "3 over 4" or "three fourths"; the scorer treats both the same
PRODUCT = ("engine", ":(exclude)engine/dev", ":(exclude)engine/browser_check")
TITLES = {"A": "Massachusetts 2025 state tests, publisher's own spoken text",
          "B": "New York 2024-25, Oklahoma and Core Knowledge, AI labels",
          "C": "real worksheets, AI labels"}
# what is printed, in this order. The first line is the one that leads (docs/CONTRACTS.md, Dec 23, 2026).
RATES = {"right_wording": ("right_wording", "labels"), "right": ("right", "labels"), "found": ("found", "labels"),
         "cant_tell": ("cant_tell", "labels"), "missed": ("missed", "labels"), "wrong_real": ("wrong_real", "labels"),
         "wrong_ok": ("wrong_ok", "labels"), "right_wording_of_answered": ("right_wording", "answered"),
         "right_of_answered": ("right", "answered")}
NAMES = {"right_wording": "right, wording allowed", "right": "right, word for word", "found": "found",
         "cant_tell": "can't tell", "missed": "missed", "wrong_real": "wrong but said ok, wording allowed",
         "wrong_ok": "wrong but said ok, word for word", "right_wording_of_answered": "of what it answered: right, wording",
         "right_of_answered": "of what it answered: right, exact"}


@dataclass
class TestSet:
    name: str
    title: str
    pdfs: Path                           # folder of the PDFs
    docs: dict[str, str]                 # document name -> sha256 of its PDF
    labels: Path | None = None           # None: the labels are the Alt text inside the PDFs


@dataclass
class Inputs:
    labels: list[dict]
    notes: list[str] = field(default_factory=list)


def _table(path: Path, split: str) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as stream:
        return {r["doc"]: r["sha256"] for r in csv.DictReader(stream) if r["split"] == split}


def real_sets(root: Path = ROOT, labels_b: Path | None = None) -> dict[str, TestSet]:
    worksheets = REPO / "data" / "worksheets-files.csv"
    return {
        "A": TestSet("A", TITLES["A"], root / "frozen", _table(MANIFEST, "frozen_a")),
        "B": TestSet("B", TITLES["B"], root / "frozen", _table(MANIFEST, "frozen_b"),
                     labels_b or root / "labels" / "frozen_b" / "final.jsonl"),
        "C": TestSet("C", TITLES["C"], root / "frozen" / "C", _table(worksheets, "frozen_c"),
                     root / "frozen" / "C" / "labels" / "final.jsonl"),
    }


# ------------------------------------------------------------------ inputs

def load(group: TestSet) -> Inputs:
    """Labels of one set, each PDF checked against its recorded sha256. Problems that would only stop the run for a
    silly reason are repaired or left out, and counted in the notes. Error messages never hold label text."""
    if group.labels is None:
        inputs = Inputs([])
        for doc in sorted(group.docs):
            inputs.labels += extract_document(doc, _pdf(group, doc))[1]
    else:
        inputs = _label_file(group)
        for doc in sorted({lb["doc"] for lb in inputs.labels}):
            _pdf(group, doc)
    if not inputs.labels:
        raise ValueError(f"set {group.name}: no labels")
    return inputs


def _pdf(group: TestSet, doc: str) -> bytes:
    path = group.pdfs / f"{doc}.pdf"
    if doc not in group.docs:
        raise ValueError(f"set {group.name}: the labels name a document that is not in this set")
    if not path.is_file():
        raise ValueError(f"set {group.name}: {doc}.pdf is not there")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != group.docs[doc]:
        raise ValueError(f"set {group.name}: {doc}.pdf is not the file that was recorded (sha256 differs)")
    return data


def _label_file(group: TestSet) -> Inputs:
    if not group.labels.is_file():
        raise ValueError(f"set {group.name}: no label file {group.labels.name}")
    kept, seen, notes = [], set(), Counter()
    for n, text in enumerate(group.labels.read_text(encoding="utf-8").splitlines(), 1):
        if not text.strip():
            continue
        try:
            row = json.loads(text)
            kind = str(row.get("kind", "")).replace("_", " ")
            row["kind"] = kind if kind in (*scorer.KINDS, "other") else "other"
        except (ValueError, AttributeError):
            raise ValueError(f"set {group.name}: line {n} of the label file is not a JSON object") from None
        try:
            scorer.validate(row, label=True)
            if row.get("bbox") is None:
                raise ValueError
        except ValueError:
            notes["left out: no usable box, page or words"] += 1
            continue
        if scorer.key(row) in seen:                          # two labels, one name: both count
            notes["given a new id: two labels had the same one"] += 1
            row["id"] = f"{row['id']}-line{n}"
        seen.add(scorer.key(row))
        kept.append(row)
    return Inputs(kept, [f"{many} label(s) {why}" for why, many in sorted(notes.items())])


# ------------------------------------------------------------------ engine and scores

def run_engine(group: TestSet, labels: list[dict], mode: str) -> tuple[list[dict], list[str]]:
    """Every labelled page, one document after the other. One broken file must not lose the test: its labels count as
    missed and the report says so."""
    pages = defaultdict(set)
    for lb in labels:
        pages[lb["doc"]].add(lb["page"])
    readings, notes = [], []
    for doc in sorted(pages):
        try:
            got = read((group.pdfs / f"{doc}.pdf").read_bytes(), doc=doc, pages=sorted(pages[doc]), fraction_style=STYLE,
                       mode=mode)
        except Exception as exc:
            notes.append(f"the engine stopped on {doc} ({type(exc).__name__}); its labels count as missed")
            continue
        if odd := sum(any(STOPPED in p for p in r.get("problems") or []) for r in got):
            notes.append(f"the engine stopped on {odd} formula(s) in {doc}; they count as can't tell")
        readings += [{k: r[k] for k in ("doc", "page", "id", "bbox", "speech", "status", "confidence")} for r in got]
    return readings, notes


def on_scans(group: TestSet, labels: list[dict]) -> int:
    """How many labels sit on a page without any text in the file (one big picture). The app cannot read those; they
    count as missed like every other miss, but the report should say why."""
    pages = Counter((lb["doc"], lb["page"]) for lb in labels)
    many = 0
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)    # its remarks on fonts could show what a file holds
    for doc in sorted({d for d, _ in pages}):
        try:
            leaves = PdfReader(group.pdfs / f"{doc}.pdf").pages
            many += sum(n for (d, page), n in pages.items() if d == doc and not leaves[page - 1].extract_text().strip())
        except Exception:                                    # only a note: it must not stop the test
            continue
    return many


def summary(labels: list[dict], readings: list[dict], rule: str = "old") -> dict:
    """Numbers only. `right` keeps the scorer's meaning (bench/score.py); `right_wording` adds the wording list.
    rule "same": labels and readings carry boxes rebuilt by bench/same_height.py, matched with its neighbour guard."""
    rows, extras = outcomes(labels, readings, rule=rule)
    docs = sorted({lb["doc"] for lb in labels})
    by_doc = {d: counts([r for r in rows if r["label"]["doc"] == d]) for d in docs}
    kinds = {k: counts([r for r in rows if r["label"]["kind"] == k]) for k in (*scorer.KINDS, "other")}
    return {"documents": len(docs), "pages": len({(lb["doc"], lb["page"]) for lb in labels}),
            "total": add(list(by_doc.values())), "rates": intervals(by_doc, RATES),
            "kinds": {k: c for k, c in kinds.items() if c["labels"]}, "by_doc": by_doc,
            "no_label": {"all": len(extras), "ok": sum(r["status"] == "ok" for r in extras)}}


def both_rules(group: TestSet, labels: list[dict], readings: list[dict]) -> dict:
    """The two ways to match a label to a reading (docs/CONTRACTS.md, Dec 23, 2026). "same" leads: label and reading
    boxes rebuilt with one letter-height rule, then the 0.50 cut. "old" is printed beside it: each box as it is. What
    counts as a right reading is the same in both. The PDFs are opened for letter positions only."""
    def pdf_of(doc: str) -> bytes:
        return _pdf(group, doc)
    return {"same": summary(with_same_height(labels, pdf_of), with_same_height(readings, pdf_of), rule="same"),
            "old": summary(labels, readings)}


SAME_RULE = ("Box rule: label and reading boxes rebuilt with the same letter height, then the 0.50 cut. This leads "
             "(decided Dec 23, 2026, before any scored run).")
OLD_RULE = "Old rule, printed beside it: each box as it was drawn, then the 0.50 cut."


def table(result: dict, old: dict | None = None) -> list[str]:
    """One set. With `old`, the old box rule's count and share stand beside the leading rule's (docs/CONTRACTS.md)."""
    def share(v):
        return "—" if v is None else f"{100 * v:.1f}%"
    total = result["total"]
    lines = [f"{total['labels']} labels on {result['pages']} pages of {result['documents']} documents", ""]
    if old:
        lines += [SAME_RULE, OLD_RULE, ""]
    lines.append(f"{'':<38}{'count':>7}{'share':>8}" + (f"{'old rule':>10}{'share':>8}" if old else "")
                 + "   95% range (whole documents redrawn)")
    for name, title in NAMES.items():
        rate = result["rates"][name]
        ci = rate["ci95"]
        beside = f"{old['total'][RATES[name][0]]:>10}{share(old['rates'][name]['estimate']):>8}" if old else ""
        lines.append(f"{title:<38}{total[RATES[name][0]]:>7}{share(rate['estimate']):>8}{beside}   "
                     + (f"{share(ci[0])} to {share(ci[1])}" if ci and result["documents"] > 1 else "— (needs two documents)"))
    lines += ["", f"Readings with no label on these pages: {result['no_label']['all']} ({result['no_label']['ok']} of them ok)"
              + (f"; old rule {old['no_label']['all']} ({old['no_label']['ok']} ok)" if old else "")
              + ". A label may be missing, so they count neither for nor against.", "",
              f"{'kind':<14}" + "".join(f"{h:>12}" for h in ("labels", "wording", "exact", "can't tell", "missed", "wrong ok"))]
    for kind, c in result["kinds"].items():
        lines.append(f"{kind:<14}" + "".join(f"{c[f]:>12}" for f in
                                             ("labels", "right_wording", "right", "cant_tell", "missed", "wrong_real")))
    return lines


# ------------------------------------------------------------------ which engine

def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True, text=True).stdout.strip()


def engine_commit(asked: str) -> str:
    """The last commit that changed the engine, as of `asked`. Refuses when the files here are not that engine."""
    try:
        full = git("rev-parse", "--verify", f"{asked}^{{commit}}")
    except subprocess.CalledProcessError:
        raise ValueError(f"no commit {asked} in this repo") from None
    if git("diff", "--name-only", full, "--", *PRODUCT) or git("status", "--porcelain", "--", *PRODUCT):
        raise ValueError(f"the engine files here are not the ones of {asked}. Check out that commit first")
    return git("log", "-1", "--format=%H", full, "--", *PRODUCT)


# ------------------------------------------------------------------ rehearsal on practice files

def rehearsal(root: Path) -> dict[str, TestSet]:
    """The same folders and file names as the real sets, filled with copies of PRACTICE files. The labels get the split
    "frozen_practice", so every check for frozen rows is walked through too."""
    (root / "frozen" / "C" / "labels").mkdir(parents=True)
    (root / "labels" / "frozen_b").mkdir(parents=True)

    def copy(source: Path, folder: Path) -> str:
        if scorer.frozen_path(source):
            raise ValueError("the rehearsal copies practice files only")
        shutil.copyfile(source, folder / source.name)
        return hashlib.sha256(source.read_bytes()).hexdigest()

    def relabel(source: Path, target: Path) -> set[str]:
        if scorer.frozen_path(source):
            raise ValueError("the rehearsal copies practice files only")
        rows = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
        if any(scorer.frozen_marker(str(r[f])) for r in rows for f in ("doc", "split")):
            raise ValueError("the rehearsal copies practice files only")
        target.write_text("".join(json.dumps({**r, "split": "frozen_practice"}) + "\n" for r in rows))
        return {r["doc"] for r in rows}

    a = {"ma2024g10": copy(ROOT / "ma2024g10.pdf", root / "frozen")}
    b_labels, c_labels = root / "labels" / "frozen_b" / "final.jsonl", root / "frozen" / "C" / "labels" / "final.jsonl"
    b = {d: copy(ROOT / f"{d}.pdf", root / "frozen") for d in relabel(ROOT / "labels" / "dev2.jsonl", b_labels)}
    c = {d: copy(DEV3 / f"{d}.pdf", root / "frozen" / "C")
         for d in relabel(REPO / "bench" / "worksheets-dev3.jsonl", c_labels)}
    say = "PRACTICE stand-in for set {}: {}".format
    return {"A": TestSet("A", say("A", "Massachusetts 2024 grade 10"), root / "frozen", a),
            "B": TestSet("B", say("B", "New York 2023 (DEV-2)"), root / "frozen", b, b_labels),
            "C": TestSet("C", say("C", "DEV-3 worksheets"), root / "frozen" / "C", c, c_labels)}
