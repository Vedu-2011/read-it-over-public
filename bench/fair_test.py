"""Plain Claude and two simple baselines on the locked final test, next to the app's saved answers. One run.

    python -m bench.fair_test practice                        # the scorer gives back the practice numbers (offline)
    python -m bench.fair_test ask --dry                       # pages, calls and a cost estimate; calls nothing
    python -m bench.fair_test ask --out FOLDER --cap 5        # needs ANTHROPIC_API_KEY and the anthropic package
    python -m bench.fair_test score [--claude FOLDER] [--write]   # offline; --write fills docs/evidence/FAIR-TEST.md
    python -m bench.fair_test misses --out FOLDER             # the app's misses in sets A and C, to sort by hand
    python -m bench.fair_test causes --out FOLDER             # counts the sorted causes, and the second sorter's

The request, the schema, the model, the effort, the picture size and the matching rule are the practice ones, imported
from engine/dev/plain_ai.py. Each set is scored twice, both ways fixed before the first score: with the practice rule as
it is, and with the final test's own wording list (worksheets_report.loose: "negative" = "minus", "three times open
parenthesis" = "three open parenthesis") put on the labels and on every row alike. Every PDF loses its Alt and ActualText
before anything is read from it: in set A they are the answer key. FOLDER must be outside git, because it holds answers
and test text. This script prints numbers, names of sets and names of causes, never a label, an answer or page text.
"""
from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import io
import json
import logging
import os
import random
import re
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from pypdf import PdfReader

from bench import frozen_sets
from bench.baselines import read_glyphs, stored_order, strip_alternates
from bench.score import KINDS, SEED
from bench.worksheets_report import RESAMPLES, centre_inside, loose, outcomes
from engine.dev.plain_ai import DPI, EFFORT, MODEL, PRICE, REQUEST, SAVED, SCHEMA, match, plain

REPO = Path(__file__).resolve().parents[1]
REPORT = REPO / "docs" / "evidence" / "FAIR-TEST.md"
RUN = Path("frozen") / "runs" / "rules-2b29e7a9d4"          # the app's saved final-test answers, under ROOT
SAVED_SHA = {"A": "362e648dd62c73b14e2a7a53e0a06fb74246be7adf8a7e1d8e52f9fd6bff6f80",          # as logged in RUNS.md
             "B": "bc8e8e1bb7fd7edf1bb1b4c03e27b3cdaa2a2abbcdc1aa58831ac34aba21b528",
             "C": "f5d32655ac155ee820dbf55151921387fe87fec7aedac185798073bbaf9cabea"}
ENGINE = "2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201"
WAYS = ("text", "picture")
MAX_TOKENS = 16000                                          # as in plain_ai.py
TRIES = 3
WORKERS = 4
WAITS = (15, 60)                                            # seconds before the second and the third try
APP, FINDER_OFF, STORED = "Read It Over", "Read It Over, trained finder off", "Stored text order, given the box"
PICTURE, TEXT = "Plain Claude, page picture", "Plain Claude, page text"
ORDER = (APP, PICTURE, TEXT, FINDER_OFF, STORED)
START, END = "<!-- numbers from bench/fair_test.py: start -->", "<!-- numbers from bench/fair_test.py: end -->"
SAMPLE = 100


def quiet() -> None:
    for name in ("pypdf", "pdfminer"):                      # their remarks could show what a file holds
        logging.getLogger(name).setLevel(logging.CRITICAL)


def outside_git(folder: Path) -> Path:
    folder = folder.expanduser().resolve()
    if any((parent / ".git").exists() for parent in (folder, *folder.parents)):
        raise SystemExit("--out must be a folder outside git: it holds test text")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def pages_of(labels: list[dict]) -> list[tuple[str, int]]:
    return sorted({(lb["doc"], lb["page"]) for lb in labels})


# ------------------------------------------------------------------ what Claude is shown

def content(stripped_pdf: bytes, page: int, way: str, lock: threading.Lock) -> list[dict]:
    """The same message as plain_ai.content, from a PDF already without Alt and ActualText."""
    if way == "text":
        stored = PdfReader(io.BytesIO(stripped_pdf)).pages[page - 1].extract_text()
        stored = stored.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
        return [{"type": "text", "text": f"<page>\n{stored}\n</page>\n\n{REQUEST}"}]
    import pypdfium2
    with lock:                                              # PDFium is not thread safe
        image = pypdfium2.PdfDocument(stripped_pdf)[page - 1].render(scale=DPI / 72).to_pil()
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    data = base64.standard_b64encode(buffer.getvalue()).decode()
    return [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
            {"type": "text", "text": REQUEST}]


# ------------------------------------------------------------------ ask (the only part that costs money)

def dollars(tokens: list[int]) -> float:
    return (tokens[0] * PRICE[0] + tokens[1] * PRICE[1]) / 1e6


WORST = dollars([12000, MAX_TOKENS])                        # what a call counts for until its real price is known
REFUSED_IN_A_ROW = 3


class Answers:
    """FOLDER/answers.jsonl: one line before each call and one after it, on disk before anything else happens. A second run
    reads them back. A call whose end is not in the file (lost connection, killed run) keeps counting as WORST."""

    def __init__(self, folder: Path):
        self.path, self.lock = folder / "answers.jsonl", threading.Lock()
        self.setup = {"model": MODEL, "effort": EFFORT, "dpi": DPI, "max_tokens": MAX_TOKENS,
                      "request": hashlib.sha256((REQUEST + json.dumps(SCHEMA, sort_keys=True)).encode()).hexdigest()}
        about = folder / "setup.json"
        if about.exists() and json.loads(about.read_text()) != self.setup:
            raise SystemExit("the answers in this folder were asked for in another way; use a new folder")
        about.write_text(json.dumps(self.setup, indent=1) + "\n")
        self.said: dict[str, list[str]] = {}
        self.bad: Counter = Counter()                       # replies without a usable answer, per page and way
        self.open: Counter = Counter()                      # calls sent, end not known
        self.spent = 0.0
        text = self.path.read_text(encoding="utf-8") if self.path.exists() else ""
        if text and not text.endswith("\n"):                # the machine stopped in the middle of a line
            text = text[:text.rfind("\n") + 1]
            self.path.write_text(text, encoding="utf-8")
        for line in text.splitlines():
            self._take(json.loads(line))

    def _take(self, row: dict) -> None:
        key = row["key"]
        if row["event"] == "sent":
            self.open[key] += 1
            self.spent += WORST
            return
        if row["event"] == "lost":                          # sent, no reply: it may have been paid for
            return
        self.open[key] -= 1
        self.spent += dollars(row["tokens"]) - WORST
        if row["event"] == "reply" and row["said"] is None:
            self.bad[key] += 1
        elif row["event"] == "reply":
            self.said[key] = row["said"]

    def add(self, key: str, event: str, tokens=(0, 0), said=None, stop=None) -> None:
        row = {"key": key, "event": event, "tokens": list(tokens), "said": said, "stop": stop}
        with self.lock:
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            self._take(row)

    def done(self, key: str) -> bool:
        return key in self.said or self.bad[key] >= TRIES


def usable(reply) -> list[str] | None:
    if reply.stop_reason != "end_turn":
        return None
    try:
        said = json.loads(next(b.text for b in reply.content if b.type == "text"))["expressions"]
    except (StopIteration, ValueError, KeyError, TypeError):
        return None
    return said if isinstance(said, list) and all(isinstance(s, str) for s in said) else None


def ask(jobs: dict[str, Callable[[], list[dict]]], folder: Path, cap: float, client, sleep=time.sleep) -> dict:
    """`jobs`: key -> a function that builds the message. A reply without a usable answer is a failed try; after three
    the page counts as nothing found. No reply at all (network, busy or refusing service) says nothing about Claude: after
    three the page is left for the next run of the same command."""
    folder = outside_git(folder)
    with (folder / "lock").open("w") as guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("another run is writing to this folder") from None
        answers = Answers(folder)
        room, halted, busy, refused = threading.Condition(), [], [0], []

        def may_call(key: str) -> bool:
            """Wait until the cap has room for one more worst-case call. False: it never will."""
            with room:
                while not halted:
                    if answers.spent + WORST <= cap:
                        answers.add(key, "sent")
                        busy[0] += 1
                        return True
                    if not busy[0]:
                        halted.append("cap")
                        break
                    room.wait()
                return False

        def failed(key: str, error: Exception) -> bool:
            """Write down what happened. True: asking this page again now is no use."""
            status, cause = getattr(error, "status_code", None), type(error.__cause__).__name__
            if status is None and any(c.__name__ == "APIConnectionError" for c in type(error).__mro__):
                answers.add(key, "not sent" if cause in ("ConnectError", "ConnectTimeout") else "lost")
                return False
            if status is None:                              # not from the service: a mistake in this program
                halted.append(f"error {type(error).__name__}")
                return True
            answers.add(key, "refused", stop=str(status))
            if status in (400, 413):                        # this page, or the whole account (no credit left)?
                refused.append(key)
                if len(refused) >= REFUSED_IN_A_ROW:
                    halted.append(f"error {status}")
                return True
            if status in (408, 409, 429) or status >= 500:
                return False
            halted.append(f"error {status}")
            return True

        def one(key: str) -> None:
            message = None
            for go in range(TRIES):
                if answers.done(key) or halted:
                    return
                message = message or jobs[key]()
                if go:
                    sleep(WAITS[min(go, len(WAITS)) - 1])
                if not may_call(key):
                    return
                try:
                    reply = client.messages.create(
                        model=MODEL, max_tokens=MAX_TOKENS,
                        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
                        messages=[{"role": "user", "content": message}])
                    answers.add(key, "reply", (reply.usage.input_tokens, reply.usage.output_tokens), usable(reply),
                                reply.stop_reason)
                    refused.clear()
                except Exception as error:
                    with room:
                        if failed(key, error):
                            return
                finally:
                    with room:
                        busy[0] -= 1
                        room.notify_all()

        with ThreadPoolExecutor(WORKERS) as pool:
            try:
                for future in [pool.submit(one, key) for key in jobs]:
                    future.result()
            except BaseException:                           # Ctrl-C: let the open calls land, start no new ones
                halted.append("stopped")
                pool.shutdown(wait=False, cancel_futures=True)
                raise
        return {"calls": len(jobs), "answered": sum(k in answers.said for k in jobs),
                "gave up after 3 replies": sum(k not in answers.said and answers.bad[k] >= TRIES for k in jobs),
                "left to ask": sum(not answers.done(k) for k in jobs), "dollars": round(answers.spent, 2),
                "stopped by": halted[0] if halted else None}


def stripped(group: frozen_sets.TestSet) -> Callable[[str], bytes]:
    kept, lock = {}, threading.Lock()

    def get(doc: str) -> bytes:
        with lock:
            if doc not in kept:
                kept[doc] = strip_alternates(frozen_sets._pdf(group, doc))
            return kept[doc]
    return get


def frozen_jobs(groups: dict, labels: dict[str, list[dict]]) -> dict[str, Callable[[], list[dict]]]:
    render, jobs = threading.Lock(), {}
    for name, group in groups.items():
        pdf = stripped(group)
        for doc, page in pages_of(labels[name]):
            for way in WAYS:
                jobs[f"{name}/{doc}/{page}/{way}"] = (
                    lambda pdf=pdf, doc=doc, page=page, way=way: content(pdf(doc), page, way, render))
    return jobs


def estimate(pages: int) -> float:
    """Expected dollars, from the practice pages where Claude listed at least one item."""
    saved = json.loads(SAVED.read_text())["answers"]
    expected = 0.0
    for way in WAYS:
        costs = [dollars(a["tokens"]) for key, a in saved.items() if key.endswith(way) and a["said"]]
        expected += pages * sum(costs) / len(costs)
    return expected


# ------------------------------------------------------------------ score

def as_said(speech: str) -> str:
    return speech


def found_later(speech: str) -> str:
    """Two gaps in the rule that I saw only when I read the misses, AFTER the score: the app says the sign \u03c0 where the
    key says "pi", and two keys say "to the power of begin ... end". Never used for the scores, only for the last table."""
    speech = re.sub(r"\bpower of begin (.*?) end\b", r"power of \1", speech.replace("\u03c0", " pi "))
    return loose(speech)


RULES = {"the practice rule": as_said, "the final test's own wording list": loose}
LATER = "found after the run"
WORDINGS = {**RULES, LATER: found_later}


def hits(labels: list[dict], answer: Callable[[str, int], list[str]], wording=as_said) -> list[bool]:
    """match() page by page, in label order: the one rule for the Claude rows and the app rows."""
    by_page = defaultdict(list)
    for n, lb in enumerate(labels):
        by_page[lb["doc"], lb["page"]].append(n)
    found = [False] * len(labels)
    for (doc, page), here in by_page.items():
        for n, ok in zip(here, match([wording(labels[n]["speech"]) for n in here],
                                       [wording(s) for s in answer(doc, page)]), strict=True):
            found[n] = ok
    return found


def spoken(readings: list[dict]) -> Callable[[str, int], list[str]]:
    by_page = defaultdict(list)
    for r in readings:
        if r["status"] == "ok":
            by_page[r["doc"], r["page"]].append(r["speech"])
    return lambda doc, page: by_page[doc, page]


def draws(docs: list[str]) -> list[list[str]]:
    rng = random.Random(SEED)
    return [rng.choices(docs, k=len(docs)) for _ in range(RESAMPLES)]


def middle(values: list[float]) -> tuple[float, float]:
    values = sorted(values)
    return values[int(.025 * (len(values) - 1))], values[int(.975 * (len(values) - 1))]


def ranges(labels: list[dict], mine: list[bool], app: list[bool]) -> dict:
    """95% ranges by redrawing whole documents: this row's share, and the app's share minus this row's."""
    many, right, theirs = Counter(), Counter(), Counter()
    for lb, a, b in zip(labels, mine, app, strict=True):
        many[lb["doc"]] += 1
        right[lb["doc"]] += a
        theirs[lb["doc"]] += b
    share, gap = [], []
    for picked in draws(sorted(many)):
        n = sum(many[d] for d in picked)
        share.append(sum(right[d] for d in picked) / n)
        gap.append(sum(theirs[d] - right[d] for d in picked) / n)
    return {"share": middle(share), "gap": middle(gap)}


def saved_readings(root: Path, name: str) -> list[dict]:
    data = (root / RUN / f"set-{name}-readings.jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != SAVED_SHA[name]:
        raise SystemExit(f"set {name}: the app's saved answers are not the ones in bench/RUNS.md")
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def finder_off(group: frozen_sets.TestSet, labels: list[dict]) -> list[dict]:
    from engine.reader import read
    pages = defaultdict(set)
    for lb in labels:
        pages[lb["doc"]].add(lb["page"])
    return [r for doc in sorted(pages)
            for r in read(frozen_sets._pdf(group, doc), doc=doc, pages=sorted(pages[doc]),
                          fraction_style=frozen_sets.STYLE, mode="rules", finder="rules")]


def stored_under(pdf: Callable[[str], bytes], labels: list[dict]) -> list[str]:
    """bench/baselines.py's stored-order text under each label's own box."""
    glyphs, out = {}, []
    for lb in labels:
        if lb["doc"] not in glyphs:
            glyphs[lb["doc"]] = read_glyphs(pdf(lb["doc"])).glyphs
        out.append(" ".join(stored_order(glyphs[lb["doc"]][lb["page"]], lb["bbox"]).split()))
    return out


def row(found: dict[str, list[bool]], cant_tell: int) -> dict:
    """`found`: rule -> one yes or no per label."""
    return {"found": found, "cant_tell": cant_tell}


def both(labels: list[dict], answer: Callable[[str, int], list[str]]) -> dict[str, list[bool]]:
    return {rule: hits(labels, answer, wording) for rule, wording in WORDINGS.items()}


def claude_row(labels: list[dict], name: str, way: str, answers: Answers) -> dict:
    said = {(d, p): answers.said.get(f"{name}/{d}/{p}/{way}", []) for d, p in pages_of(labels)}
    unsure = plain("can't tell")
    return row(both(labels, lambda d, p: said[d, p]), sum(plain(s) == unsure for v in said.values() for s in v))


def app_row(labels: list[dict], readings: list[dict]) -> dict:
    where = set(pages_of(labels))
    return row(both(labels, spoken(readings)),
               sum(r["status"] != "ok" and (r["doc"], r["page"]) in where for r in readings))


def stored_row(labels: list[dict], pdf: Callable[[str], bytes]) -> dict:
    texts = stored_under(pdf, labels)
    return row({rule: [bool(t) and match([wording(lb["speech"])], [wording(t)])[0]
                       for lb, t in zip(labels, texts, strict=True)] for rule, wording in WORDINGS.items()},
               sum(not t for t in texts))


def table(title: str, labels: list[dict], rows: dict[str, dict]) -> list[str]:
    pct = lambda v: f"{100 * v:.1f}%"                       # noqa: E731
    points = lambda v: f"{100 * v:+.1f}"                    # noqa: E731
    kinds = Counter(lb["kind"] for lb in labels)
    kinds = [(k, kinds[k]) for k in (*KINDS, "other") if kinds[k]]
    lines = [f"### {title}", "", f"{len(labels)} pieces of math on {len(pages_of(labels))} pages of "
             f"{len({lb['doc'] for lb in labels})} documents.", ""]
    for rule in RULES:
        app = rows[APP]["found"][rule]
        lines += [f"With {rule}:", "",
                  "| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says \"can't tell\" |",
                  "|---|---|---|---|---|---|"]
        for name in ORDER:
            if name not in rows:
                lines.append(f"| {name} | **NOT RUN YET** | | | | |")
                continue
            found = rows[name]["found"][rule]
            r = ranges(labels, found, app)
            gap = "" if name == APP else (f"{points((sum(app) - sum(found)) / len(labels))} "
                                          f"({points(r['gap'][0])} to {points(r['gap'][1])})")
            lines.append(f"| {name} | {sum(found)} of {len(labels)} | {pct(sum(found) / len(labels))} | "
                         f"{pct(r['share'][0])} to {pct(r['share'][1])} | {gap} | {rows[name]['cant_tell']} |")
        lines += ["", "Right, by kind:", "", "| Who | " + " | ".join(f"{k} ({n})" for k, n in kinds) + " |",
                  "|---|" + "---|" * len(kinds)]
        for name in ORDER:
            found = rows[name]["found"][rule] if name in rows else [False] * len(labels)
            got = Counter(lb["kind"] for lb, ok in zip(labels, found, strict=True) if ok)
            lines.append(f"| {name} | " + " | ".join(str(got[k]) if name in rows else "" for k, _ in kinds) + " |")
        lines.append("")
    return lines


def later_table(sets: dict[str, tuple[int, dict[str, dict]]]) -> list[str]:
    """What the two gaps found after the run would change, for every row alike. The scores above stay as they are."""
    lines = ["### Found after the run (not the score)", "",
             "The same answers with two more wordings counted as equal: the sign \u03c0 as \"pi\", and a power that the key "
             "spells \"begin ... end\". I saw both only when I read the misses. In brackets: the score with the final "
             "test's own wording list.", "",
             "| Who | " + " | ".join(f"Set {name} ({many})" for name, (many, _) in sets.items()) + " |",
             "|---|" + "---|" * len(sets)]
    for who in ORDER:
        cells = [f"{sum(rows[who]['found'][LATER])} ({sum(rows[who]['found'][list(RULES)[-1]])})" if who in rows
                 else "**NOT RUN YET**" for _, rows in sets.values()]
        lines.append(f"| {who} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def score(root: Path, claude: Path | None, accept_missing: bool = False) -> list[str]:
    frozen_sets.engine_commit(ENGINE)                       # the finder-off row must be the same engine
    if claude and not (claude.expanduser() / "answers.jsonl").is_file():
        raise SystemExit("no answers.jsonl in the --claude folder")
    answers = Answers(outside_git(claude)) if claude else None
    out, sets, failed, missing = [], {}, 0, 0
    for name, group in frozen_sets.real_sets(root).items():
        labels = frozen_sets.load(group).labels
        rows = {APP: app_row(labels, saved_readings(root, name)), FINDER_OFF: app_row(labels, finder_off(group, labels)),
                STORED: stored_row(labels, stripped(group))}
        if answers:
            keys = [f"{name}/{d}/{p}/{way}" for d, p in pages_of(labels) for way in WAYS]
            left = sum(not answers.done(k) for k in keys)
            if left and not accept_missing:
                raise SystemExit(f"set {name}: {left} of {len(keys)} answers are not there yet; finish `ask` first")
            missing += left
            failed += sum(k not in answers.said for k in keys) - left
            rows |= {PICTURE: claude_row(labels, name, "picture", answers), TEXT: claude_row(labels, name, "text", answers)}
        out += table(f"Set {name}: {group.title}", labels, rows)
        sets[name] = len(labels), rows
    out += later_table(sets)
    if answers:
        out += [f"Claude: {MODEL}, effort {EFFORT}. Counted as nothing found: {failed} answers that "
                f"were unusable three times, {missing} that never came. "
                f"Spent: ${answers.spent:.2f}.", ""]
    return out


def write(lines: list[str], path: Path = REPORT) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        raise SystemExit(f"{path.name} needs one start mark and one end mark")
    before, after = text.split(START)[0], text.split(END)[1]
    path.write_text(before + START + "\n\n" + "\n".join(lines) + "\n" + END + after, encoding="utf-8")


def practice() -> dict:
    """The practice answers saved in the repo, through this file's scorer: must give 106, 103 and 90 of 108 (first number:
    the practice rule; second: the wording list)."""
    from data.fetch import ROOT, source_path
    from engine.dev.plain_ai import LABELLED, labels as practice_labels
    from engine.reader import read
    saved, key = json.loads(SAVED.read_text())["answers"], practice_labels()
    ours = [r for d in LABELLED for r in read(source_path(ROOT, d).read_bytes(), doc=d, fraction_style="over")]
    result = {way: [sum(hits(key, lambda d, p, way=way: saved[f"{d}/{p}/{way}"]["said"] or [], w)) for w in RULES.values()]
              for way in ("picture", "text")}
    return {**result, "app": [sum(hits(key, spoken(ours), w)) for w in RULES.values()], "labels": len(key)}


# ------------------------------------------------------------------ why it misses (after the scoring, nothing is tuned)

def official(root: Path, name: str) -> list[dict]:
    """What the app did with each label under the final test's own box rule (docs/evidence/frozen/REPORT.txt)."""
    group = frozen_sets.real_sets(root)[name]

    def pdf_of(doc: str) -> bytes:
        return frozen_sets._pdf(group, doc)
    labels, readings = frozen_sets.load(group).labels, saved_readings(root, name)
    rows, _ = outcomes(frozen_sets.with_same_height(labels, pdf_of), frozen_sets.with_same_height(readings, pdf_of),
                       rule="same")
    return rows


def without_text(root: Path, name: str) -> tuple[int, int]:
    """(labels with no stored character under their box, labels). Characters are the ones pdfminer finds in the file."""
    group = frozen_sets.real_sets(root)[name]
    labels, glyphs, empty = frozen_sets.load(group).labels, {}, 0
    for lb in labels:
        if lb["doc"] not in glyphs:
            glyphs[lb["doc"]] = read_glyphs(frozen_sets._pdf(group, lb["doc"])).glyphs
        empty += not any(g["ch"].strip() and centre_inside(g["bbox"], lb["bbox"]) for g in glyphs[lb["doc"]][lb["page"]])
    return empty, len(labels)


def drawn(leaf, label, readings, zoom: int = 3):
    """The part of a page around a label: red = the label's box, blue = the app's boxes. Boxes count up from the bottom of
    the page (docs/CONTRACTS.md) and a picture counts down from the top, so the PDF library turns one into the other."""
    from ctypes import byref, c_int

    import pypdfium2.raw
    from PIL import ImageDraw
    image = leaf.render(scale=zoom).to_pil().convert("RGB")

    def dot(x, y):
        across, down = c_int(), c_int()
        pypdfium2.raw.FPDF_PageToDevice(leaf, 0, 0, *image.size, 0, x, y, byref(across), byref(down))
        return across.value, down.value

    def flipped(box, more=0):
        (x0, y0), (x1, y1) = dot(box[0] - more, box[3] + more), dot(box[2] + more, box[1] - more)
        return [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]
    pen = ImageDraw.Draw(image)
    for box in readings:
        pen.rectangle(flipped(box), outline="blue", width=2)
    pen.rectangle(flipped(label, 2), outline="red", width=2)
    x0, y0, x1, y1 = flipped(label)
    return image.crop((max(0, x0 - 120 * zoom), max(0, y0 - 50 * zoom),
                       min(image.width, x1 + 120 * zoom), min(image.height, y1 + 50 * zoom)))


def misses(root: Path, folder: Path) -> dict:
    """A seeded sample of the pieces the app did not read right in sets A and C, with a picture of each, for sorting."""
    import pypdfium2

    from engine.glyphs import read_pages
    folder, pool, groups, letters, inks = outside_git(folder), [], frozen_sets.real_sets(root), {}, {}
    for name in ("A", "C"):
        near = defaultdict(list)
        for r in saved_readings(root, name):
            near[r["doc"], r["page"]].append(r)
        pool += [(name, row, near) for row in official(root, name)
                 if row["result"] != "right" and not row["wording_only"]]
    what = lambda row: "wrong" if row["result"] == "wrong_ok" else row["result"]     # noqa: E731
    totals = Counter(f"{name} {what(row)}" for name, row, _ in pool)
    picked = sorted(random.Random(SEED).sample(range(len(pool)), min(SAMPLE, len(pool))))
    with (folder / "sample.jsonl").open("w", encoding="utf-8") as stream:
        for n, at in enumerate(picked, 1):
            name, row, near = pool[at]
            lb = row["label"]
            pdf = frozen_sets._pdf(groups[name], lb["doc"])
            x0, y0, x1, y1 = lb["bbox"]
            leaf = lb["doc"], lb["page"]
            if leaf not in inks:
                inks[leaf] = read_pages(pdf, [lb["page"]])[0].glyphs
            ink = [g for g in inks[leaf] if centre_inside(g.bbox, lb["bbox"]) and (g.ch or "?").strip()]
            around = [r for r in near[lb["doc"], lb["page"]] if r["bbox"][0] < x1 + 3 and r["bbox"][2] > x0 - 3
                      and r["bbox"][1] < y1 + 3 and r["bbox"][3] > y0 - 3]
            if lb["doc"] not in letters:
                letters[lb["doc"]] = read_glyphs(pdf).glyphs
            glyphs = [g for g in letters[lb["doc"]][lb["page"]] if centre_inside(g["bbox"], lb["bbox"])]
            stream.write(json.dumps({
                "n": n, "set": name, "doc": lb["doc"], "page": lb["page"], "id": lb["id"], "kind": lb["kind"],
                "result": what(row), "label": lb["speech"], "bbox": lb["bbox"],
                "app": row["reading"] and {k: row["reading"][k] for k in ("speech", "status", "bbox")},
                "app_near": [{k: r[k] for k in ("speech", "status", "bbox")} for r in around],
                "stored": "".join(g["ch"] for g in glyphs), "characters": len(ink),
                "visible": sum(bool(g.visible) for g in ink), "no name": sum(g.ch is None for g in ink)}) + "\n")
            drawn(pypdfium2.PdfDocument(pdf)[lb["page"] - 1], lb["bbox"], [r["bbox"] for r in around]).save(folder / f"{n:03}.png")
    return {"pool": len(pool), "read": len(picked), "by result": dict(sorted(totals.items()))}


def causes(folder: Path) -> list[str]:
    """causes.json and second.json in FOLDER: {"1": "cause", ...}. Prints counts only."""
    sample = {str(r["n"]): r for r in map(json.loads, (folder / "sample.jsonl").read_text().splitlines())}
    first = json.loads((folder / "causes.json").read_text())
    if set(first) != set(sample):
        raise SystemExit(f"{len(set(sample) ^ set(first))} pieces have no cause, or a cause without a piece")
    lines = ["| Cause | Set A | Set C | Together |", "|---|---|---|---|"]
    count = Counter((cause, sample[n]["set"]) for n, cause in first.items())
    for cause, many in Counter(first.values()).most_common():
        lines.append(f"| {cause} | {count[cause, 'A']} | {count[cause, 'C']} | {many} |")
    lines.append(f"| All | {sum(r['set'] == 'A' for r in sample.values())} | "
                 f"{sum(r['set'] == 'C' for r in sample.values())} | {len(sample)} |")
    if (folder / "second.json").exists():
        second = json.loads((folder / "second.json").read_text())
        same = sum(first[n] == cause for n, cause in second.items())
        lines += ["", f"A second sorter, who did not see these, agreed on {same} of {len(second)}."]
    return lines


# ------------------------------------------------------------------ command line

def main() -> None:
    from data.fetch import ROOT
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["practice", "ask", "score", "misses", "causes"])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--cap", type=float, default=5.0)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--claude", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--accept-missing", action="store_true",
                        help="score: a page without an answer counts as nothing found, and the report says how many")
    a = parser.parse_args()
    quiet()
    if a.step in ("misses", "causes") and not a.out:
        parser.error("--out is needed")
    if a.step == "practice":
        print(json.dumps(practice()))
    elif a.step == "ask":
        groups = frozen_sets.real_sets(ROOT)
        labels = {name: frozen_sets.load(group).labels for name, group in groups.items()}
        pages = {name: len(pages_of(rows)) for name, rows in labels.items()}
        print(f"pages {pages}, calls {sum(pages.values()) * len(WAYS)}, about ${estimate(sum(pages.values())):.2f} "
              f"if these pages are like the practice pages; it stops before ${a.cap:.2f}")
        if a.dry:
            return
        if not a.out:
            parser.error("--out is needed")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set")
        import anthropic
        result = ask(frozen_jobs(groups, labels), a.out, a.cap, anthropic.Anthropic(max_retries=0, timeout=600))
        print(json.dumps(result))
        if result["left to ask"]:
            raise SystemExit({"cap": "not finished: the cap is reached", None: "not finished: run the same command again "
                              "(nothing is asked twice)"}.get(result["stopped by"], "not finished: the service or this "
                             "program stopped it (see \"stopped by\"); fix that, then run the same command again"))
    elif a.step == "score":
        lines = score(ROOT, a.claude, a.accept_missing)
        print("\n".join(lines))
        if a.write:
            write(lines)
    elif a.step == "misses":
        print(json.dumps(misses(ROOT, a.out)))
        empty, many = without_text(ROOT, "B")
        print(f"set B: {empty} of {many} pieces have no stored character under the label's box")
    else:
        print("\n".join(causes(a.out.expanduser())))


if __name__ == "__main__":
    main()
