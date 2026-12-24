"""The three checks every engine change must pass (fh1 job 040), in one command, offline:

    .venv/bin/python -m engine.dev.guard [--save before.json] [--against before.json]

1. DEV, end to end, wording-tolerant: no "ok" reading that disagrees with a label.
2. DEV: at least 90 of the 108 labels found and right (same matching as engine.dev.plain_ai).
3. New York 2023 grades 4 to 8 (no labels): every "ok" reading is also in the saved picture answers from plain
   Claude. A reading that is not there is listed, so a person can look at the page and say who is right.

--against: also list the "ok" readings that are new or gone since a saved run.
Frozen files are never opened (dev_table.load_dev refuses them; the NY files are practice files).
"""
from __future__ import annotations

import argparse
import json
import warnings
from collections import Counter
from pathlib import Path

from bench.score import score
from data.fetch import ROOT, source_path

from ..reader import STOPPED, read
from .dev_table import DEV_DOCS, load_dev
from .plain_ai import SAVED, UNLABELLED, labels, match, plain
from .wording import tolerant

MIN_FOUND = 90
DEMO, DEMO_READINGS = "ny2023g3", 31         # the page file every demo shows: all of its readings must stay sure
# Readings the saved picture answers do not list, that fh1 looked up on the page picture and found right (job 050).
# They are still counted as different and printed every run.
LOOKED_AT = {("ny2023g8", 29, "x equals blank"): 'the page prints "Answer x = ______" under question 43',
             # fh4 080: plain percents in a sentence, each found on its page by its sentence
             **{(d, 1, "seventy five percent"): 'the cover page says "taking approximately 75% of the questions"'
                for d in ("ny2023g4", "ny2023g5", "ny2023g6", "ny2023g7", "ny2023g8")},
             ("ny2023g6", 20, "seventy five percent"): 'the page prints "The number 60 is 75% of what number?"',
             ("ny2023g7", 16, "twenty percent"): 'the page prints "Tip is 20% of the dinner bill."',
             ("ny2023g7", 23, "eighteen percent"): 'the page prints "A customer receives an 18% discount"',
             ("ny2023g7", 33, "twenty five percent"): 'the page prints "a discount of 25% off the original ticket"'}


def _tolerant_rows(rows: list[dict]) -> list[dict]:
    return [{**r, "speech": tolerant(r["speech"]) if r.get("speech") else r.get("speech")} for r in rows]


def run() -> dict:
    warnings.filterwarnings("error", message=STOPPED)          # an engine mistake must stop the guard, not pass as "Can't tell"
    out: dict = {"dev": {}, "ny": {}}
    wrong_rows = []
    readings: dict[str, list[dict]] = {}
    for doc in DEV_DOCS:
        lab, pdf = load_dev(doc)
        got = read(pdf, doc=doc, fraction_style="over")
        readings[doc] = got
        res = score(_tolerant_rows(lab), _tolerant_rows(got), resamples=1)["strata"]["overall"]
        out["dev"][doc] = {k: res[k] for k in ("eligible", "answered", "exact")}
        wrong_rows.append(res["answered"] - res["exact"])
    out["dev_wrong_ok"] = sum(wrong_rows)
    key = labels()
    found = 0
    for doc, page in sorted({(lb["doc"], lb["page"]) for lb in key}):
        here = [lb for lb in key if (lb["doc"], lb["page"]) == (doc, page)]
        mine = [r["speech"] for r in readings[doc] if r["page"] == page and r["status"] == "ok"]
        found += sum(match([lb["speech"] for lb in here], mine))
    out["dev_found"] = found
    out["demo_ok"] = sum(r["status"] == "ok" for r in readings[DEMO])
    answers = json.loads(SAVED.read_text())["answers"]
    differ, oks = [], []
    for doc in UNLABELLED:
        got = read(source_path(ROOT, doc).read_bytes(), doc=doc, fraction_style="over")
        for page in sorted({r["page"] for r in got}):
            mine = [r for r in got if r["page"] == page and r["status"] == "ok"]
            theirs = answers.get(f"{doc}/{page}/picture", {}).get("said") or []
            for r, ok in zip(mine, match([r["speech"] for r in mine], theirs)):
                oks.append([doc, page, r["id"], plain(r["speech"])])
                if not ok:
                    differ.append([doc, page, r["id"], plain(r["speech"])])
    out["ny"] = {"ok": len(oks), "same": len(oks) - len(differ), "different": differ, "readings": oks}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save")
    ap.add_argument("--against")
    a = ap.parse_args()
    res = run()
    if a.save:
        Path(a.save).write_text(json.dumps(res, indent=1) + "\n")
    print(f"DEV wrong ok: {res['dev_wrong_ok']}   DEV found: {res['dev_found']}/108   "
          f"NY ok: {res['ny']['ok']}, same as picture: {res['ny']['same']}")
    print(f"  demo file {DEMO}: {res['demo_ok']} of {DEMO_READINGS} readings sure")
    for d, v in res["dev"].items():
        print(f"  {d}: {v}")
    for row in res["ny"]["different"]:
        why = LOOKED_AT.get((row[0], row[1], row[3]))
        print("  NOT IN PICTURE:", row, f"looked at, right: {why}" if why else "")
    if a.against:
        old = json.loads(Path(a.against).read_text())
        before = Counter((d, p, s) for d, p, _i, s in old["ny"]["readings"])
        after = Counter((d, p, s) for d, p, _i, s in res["ny"]["readings"])
        for k in sorted((after - before).elements()):
            print("  NEW:", k)
        for k in sorted((before - after).elements()):
            print("  GONE:", k)
    good = res["demo_ok"] >= DEMO_READINGS and res["dev_wrong_ok"] == 0 and res["dev_found"] >= MIN_FOUND and \
        all((d, p, s) in LOOKED_AT for d, p, _i, s in res["ny"]["different"])
    print("GUARD:", "PASS" if good else "FAIL")


if __name__ == "__main__":
    main()
