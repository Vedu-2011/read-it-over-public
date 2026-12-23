"""How does plain Claude do on the same practice pages? A comparison only: the product never calls an AI service.

Two ways a teacher could use a chatbot today:
  text      paste the page's text, as the PDF stores it
  picture   show it a picture of the page
Both get the same request, including how to word fractions, powers and brackets, so wording costs it nothing.

    python -m engine.dev.plain_ai ask --max-dollars 20     # needs ANTHROPIC_API_KEY and the anthropic package
    python -m engine.dev.plain_ai score                    # offline, writes docs/evidence/PLAIN-AI.md

Only practice files are allowed. The frozen test files are refused.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from data.fetch import ROOT, source_path

from ..reader import read
from .finder_table import EVIDENCE
from .wording import tolerant

MODEL = "claude-opus-5-6"
EFFORT = "medium"
PRICE = (4.0, 20.0)                       # dollars per million tokens, in and out
DPI = 110
LABELLED = ("ma2024g10", "ny2023g3")      # practice pages with an answer key
UNLABELLED = tuple(f"ny2023g{g}" for g in (4, 5, 6, 7, 8))     # practice pages without one: used to cross-check
SAVED = EVIDENCE / "plain-ai-answers.json"

REQUEST = """List the math on this page so a screen reader can say it.

Include every fraction, mixed number, power, root, equation, inequality, formula, and expression with a letter or an \
operation. Leave out plain numbers and ordinary sentences. Give one item for each expression as it is printed, whole \
and in reading order. If the same expression is printed twice, list it twice. Do not solve or correct anything.

Write each item in words, like this:
- fractions: "three over four", "two and three over four"
- powers: "x to the power of two"; for a longer power, "x to the power of n plus one end power"
- roots: "square root of x plus one end root"
- brackets: "open parenthesis", "close parenthesis"
- signs: "plus", "minus" (also for negative numbers), "multiplied by", "divided by", "equals", "is less than"
- letters: say each letter on its own: "two x y"
- subscripts: "b sub one"
Write numbers in words. If you cannot tell what an expression says, write "can't tell" for it."""

SCHEMA = {"type": "object", "properties": {"expressions": {"type": "array", "items": {"type": "string"}}},
          "required": ["expressions"], "additionalProperties": False}


def labels() -> list[dict]:
    from bench.baselines import DEMO_LABELS
    paths = (ROOT / "labels" / "ma2024g10.jsonl", DEMO_LABELS)
    return [json.loads(line) for p in paths for line in p.read_text().splitlines() if line.strip()]


def jobs() -> list[tuple[str, int, str]]:
    from pypdf import PdfReader
    out = []
    for doc in LABELLED + UNLABELLED:
        pages = len(PdfReader(source_path(ROOT, doc)).pages)
        out += [(doc, p, way) for p in range(1, pages + 1) for way in ("text", "picture")]
    return out


def content(doc: str, page: int, way: str, lock: threading.Lock) -> list[dict]:
    path = source_path(ROOT, doc)
    if way == "text":
        from pypdf import PdfReader
        stored = PdfReader(path).pages[page - 1].extract_text()
        stored = stored.encode("utf-16", "surrogatepass").decode("utf-16", "replace")    # broken letters become \ufffd
        return [{"type": "text", "text": f"<page>\n{stored}\n</page>\n\n{REQUEST}"}]
    import pypdfium2
    with lock:                                                # PDFium is not thread safe
        image = pypdfium2.PdfDocument(path)[page - 1].render(scale=DPI / 72).to_pil()
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    data = base64.standard_b64encode(buffer.getvalue()).decode()
    return [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
            {"type": "text", "text": REQUEST}]


def ask(max_dollars: float, limit: int | None) -> None:
    import anthropic
    client = anthropic.Anthropic(max_retries=5)
    saved = json.loads(SAVED.read_text()) if SAVED.exists() else {"model": MODEL, "effort": EFFORT, "dpi": DPI, "answers": {}}
    todo = [j for j in jobs() if "/".join(map(str, j)) not in saved["answers"]][:limit]
    lock, render = threading.Lock(), threading.Lock()

    def spent() -> float:
        return sum(a["tokens"][0] * PRICE[0] + a["tokens"][1] * PRICE[1] for a in saved["answers"].values()) / 1e6

    def one(job) -> None:
        if spent() >= max_dollars:
            return
        reply = client.messages.create(
            model=MODEL, max_tokens=16000,
            output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": content(*job, render)}])
        said = None
        if reply.stop_reason == "end_turn":
            said = json.loads(next(b.text for b in reply.content if b.type == "text"))["expressions"]
        with lock:
            saved["answers"]["/".join(map(str, job))] = {
                "said": said, "stop": reply.stop_reason, "tokens": [reply.usage.input_tokens, reply.usage.output_tokens]}
            SAVED.write_text(json.dumps(saved, indent=0) + "\n")

    failed = Counter()
    with ThreadPoolExecutor(8) as pool:
        for f in [pool.submit(one, j) for j in todo]:
            try:
                f.result()
            except anthropic.APIStatusError as e:
                failed[f"{e.status_code} {e.message[:120]}"] += 1
            except anthropic.APIConnectionError:
                failed["no connection"] += 1
            except ValueError as e:                           # one bad page must not stop the rest
                failed[type(e).__name__] += 1
    print(f"{len(saved['answers'])} answers saved, ${spent():.2f} spent, failed: {dict(failed)}")


def plain(speech: str) -> str:
    """Wording-tolerant form; an "end power" with nothing after it, or right before the bracket closes, changes nothing."""
    return tolerant(speech).replace(" end power close parenthesis", " close parenthesis").removesuffix(" end power")


def match(wanted: list[str], said: list[str]) -> list[bool]:
    """Which wanted readings are in the answer? Exact first, then as whole words inside a longer item (in the AI's
    favour: it may have joined two pieces). Each item can be used once for an exact match."""
    pool, found = Counter(plain(s) for s in said), []
    for w in map(plain, wanted):
        if pool[w] > 0:
            pool[w] -= 1
            found.append(True)
        else:
            found.append(None)
    left = [s for s, n in pool.items() for _ in range(n)]
    for k, w in enumerate(map(plain, wanted)):
        if found[k] is None:
            hit = next((s for s in left if f" {w} " in f" {s} "), None)
            found[k] = hit is not None
    return found


def score() -> None:
    saved = json.loads(SAVED.read_text())
    answers = saved["answers"]
    key = labels()
    ours = {d: read(source_path(ROOT, d).read_bytes(), doc=d, fraction_style="over") for d in LABELLED + UNLABELLED}
    result = {"model": saved["model"], "effort": saved["effort"], "labels": len(key), "found": {}, "missed": {}}
    said = {way: lambda d, p, way=way: answers[f"{d}/{p}/{way}"]["said"] or [] for way in ("text", "picture")}
    said["Read It Over"] = lambda d, p: [r["speech"] for r in ours[d] if r["page"] == p and r["status"] == "ok"]
    for way, answer in said.items():
        hits, missed = Counter(), []
        for doc, page in sorted({(lb["doc"], lb["page"]) for lb in key}):
            here = [lb for lb in key if (lb["doc"], lb["page"]) == (doc, page)]
            for lb, ok in zip(here, match([lb["speech"] for lb in here], answer(doc, page))):
                hits["found"] += ok
                hits["sheet" if (doc, page) == ("ma2024g10", 48) else "rest"] += ok
                if not ok:
                    missed.append([doc, page, tolerant(lb["speech"]), [tolerant(s) for s in answer(doc, page)]])
        result["found"][way], result["missed"][way] = dict(hits), missed
    result["cross_check"], result["disagree"], result["only_picture"] = {}, {}, []
    for way in ("picture", "text"):
        check, disagree = Counter(), []
        for doc in UNLABELLED:
            for page in sorted({r["page"] for r in ours[doc]}):
                mine = said["Read It Over"](doc, page)
                for speech, ok in zip(mine, match(mine, said[way](doc, page))):
                    check["same" if ok else "different"] += 1
                    if not ok:
                        disagree.append([doc, page, plain(speech), [plain(s) for s in said[way](doc, page)]])
        result["cross_check"][way], result["disagree"][way] = dict(check), disagree
    total = 0
    for doc in UNLABELLED:                                     # what the picture reader lists that this app does not
        for page in range(1, 1 + max(int(k.split("/")[1]) for k in answers if k.startswith(doc))):
            theirs = said["picture"](doc, page)
            total += len(theirs)
            result["only_picture"] += [[doc, page, plain(s)] for s, ok in
                                       zip(theirs, match(theirs, said["Read It Over"](doc, page))) if not ok]
    result["picture_items"] = total
    result["dollars"] = round(sum(a["tokens"][0] * PRICE[0] + a["tokens"][1] * PRICE[1] for a in answers.values()) / 1e6, 2)
    (EVIDENCE / "plain-ai.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: result[k] for k in ("found", "cross_check", "picture_items", "dollars")}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["ask", "score"])
    ap.add_argument("--max-dollars", type=float, default=20)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    ask(a.max_dollars, a.limit) if a.step == "ask" else score()


if __name__ == "__main__":
    main()
