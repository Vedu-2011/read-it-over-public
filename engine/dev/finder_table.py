"""How much math does the engine find? Rules, trained finder, and both, on the DEV documents.

    .venv/bin/python -m engine.dev.finder_table        # writes docs/evidence/FINDER.md and finder-table.json

A label counts as FOUND when one region covers at least 80% of its marks and at least 80% of the region is the label
(a comma or a full stop too many does not matter; half an equation does). Regions that touch no label are listed as EXTRA,
because the publisher left some real equations unlabelled: a person has to look at them before calling them false alarms.
"""
from __future__ import annotations

import json
import random
from collections import Counter, defaultdict

from engine.dev.dev_table import DEV_DOCS, EVIDENCE, load_dev
from engine.dev.labelmap import label_region
from engine.finder import FINDERS, find_math
from engine.glyphs import read_pages
from engine.rules import PageMath

SHARE = 0.8


def compare(labels: list[dict], pdf: bytes, finder: str) -> tuple[list[dict], list[dict], int]:
    """(one row per label, regions touching no label, pages read) over every page of the document."""
    by_page = defaultdict(list)
    for lb in labels:
        by_page[lb["page"]].append(lb)
    rows, extra, n_pages = [], [], 0
    for page in read_pages(pdf):
        n_pages += 1
        pm = PageMath(page)
        regions = find_math(page, finder)
        sets = [set(e.glyphs) for e in regions]
        touched = set()
        for lb in by_page[page.page]:
            want = set(label_region(pm, lb)[0])
            best = 0.0
            for k, got in enumerate(sets):
                both = len(want & got)
                if both:
                    touched.add(k)
                    best = max(best, min(both / len(want), both / len(got)))
            rows.append({"doc": lb["doc"], "id": lb["id"], "kind": lb["kind"], "speech": lb["speech"].strip(),
                         "found": best >= SHARE, "exact": best == 1.0, "overlap": round(best, 2)})
        extra += [{"page": page.page, "text": "".join(page.glyphs[i].ch or "?" for i in e.glyphs)}
                  for k, e in enumerate(regions) if k not in touched]
    return rows, extra, n_pages


def interval(rows: list[dict], n: int = 2000) -> list[float]:
    """95% interval that resamples whole pages. (Two DEV documents are too few to resample documents.)"""
    pages = defaultdict(list)
    for r in rows:
        pages[r["doc"], r["id"].split("-")[0]].append(r["found"])
    groups, rng = list(pages.values()), random.Random(20261223)
    vals = []
    for _ in range(n):
        pick = [x for g in rng.choices(groups, k=len(groups)) for x in g]
        vals.append(sum(pick) / len(pick))
    vals.sort()
    return [round(vals[int(0.025 * n)], 3), round(vals[int(0.975 * n) - 1], 3)]


def holdout_lines() -> list[str]:
    """What `train_finder --hold-out` measured, read from its saved result."""
    saved = json.loads((EVIDENCE / "finder-holdout.json").read_text())
    year = saved["held_out_year"]
    s = saved["token_scores"][f"HELD OUT {year}"]
    return [f"Shortcut check (`engine.dev.train_finder --hold-out {year}`, saved in `finder-holdout.json`): a finder that "
            f"never saw any {year} test marked {s['found']:,} of the {s['math_tokens']:,} math pieces in the seven {year} "
            f"tests ({s['recall']:.1%}), and {s['precision']:.1%} of what it marked was math. What this does not show:", "",
            "- It measures finding, not reading, and it counts pieces (numbers, letters, signs), not whole expressions.",
            "- Pieces nobody labelled either way are left out. So are formula sheets whose text is hidden behind shapes.",
            "- Massachusetts reuses its formula sheets, so part of 2023 looks like earlier years. A review counted 99 of "
            "308 labels in 2023 with the same wording as a label from an earlier year.",
            "- The shipped finder was trained on 2021 to 2023 together. This run is a separate one, made for the check."]


def decision_lines() -> list[str]:
    """Why the app's default is the rules and not the trained reading model, from the saved DEV and DEV-3 numbers.

    Rebuild those two first: `python -m engine.dev.dev_table` and `python -m bench.worksheets_report`."""
    dev = json.loads((EVIDENCE / "dev-table.json").read_text())["tolerant"]
    sheets = json.loads((EVIDENCE / "worksheets.json").read_text())["modes"]
    rows = []
    for name, checked, mode in (("Rules", "rules_checker", "rules"), ("Trained model", "model_checker", "model")):
        d, w = dev[checked]["strata"]["overall"], sheets[mode]
        t, ci = w["total"], w["intervals"]["right_wording"]["ci95"]
        rows.append((name, d, t, f"| {name} | {d['exact']} of {d['eligible']} | {d['answered'] - d['exact']} | "
                                 f"{t['right_wording']} of {t['labels']} ({ci[0]:.0%} to {ci[1]:.0%}) | {t['cant_tell']} | "
                                 f"{t['wrong_real']} |"))
    (_, rules_dev, rules, _), (_, model_dev, model, _) = rows
    ahead = rules_dev["exact"] >= model_dev["exact"] and rules["right_wording"] >= model["right_wording"]
    return ["## Which one reads: rules or the trained model? (job 050, numbers from job 060)", "",
            "Finding and reading are two steps. The trained finder stays on (finder \"both\"). For reading, once the math is found:", "",
            "| Reads with | DEV right | DEV wrong ok | DEV-3 right (95% interval, by document) | DEV-3 can't tell | "
            "DEV-3 wrong ok |", "|---|---:|---:|---:|---:|---:|", *(r[3] for r in rows), "",
            "Both count wording differences as right (engine/dev/wording.py) and both use the checker. DEV is state tests, DEV-3 is "
            "real worksheets with AI labels. Both are practice files I tuned on.", "",
            ("**Decision: the rules stay the app's default.** They are ahead on both sets." if ahead else
             "**The rules are NOT ahead on both sets any more. Decide again before shipping.**")
            + " The model was trained on made-up pages before this job, so it has never seen units, answer lines or working over "
            "several lines, and it answers \"can't tell\" there. The rules were extended for those by hand, on these same pages, so part "
            "of their lead comes from that. The wrong ok on DEV-3 are looked at one by one in `WORKSHEETS.md`.", "",
            "What would change this: training the model on the new layouts, then a lead on both sets with no more wrong ok.", ""]


def main() -> None:
    result = {}
    loaded = {doc: load_dev(doc) for doc in DEV_DOCS}
    for finder in FINDERS:
        rows, extra, pages = [], {}, 0
        for doc, (labels, pdf) in loaded.items():
            r, e, n = compare(labels, pdf, finder)
            rows += r
            extra[doc] = e
            pages += n
        kinds = sorted({r["kind"] for r in rows})
        result[finder] = {
            "labels": len(rows), "found": sum(r["found"] for r in rows), "exact": sum(r["exact"] for r in rows),
            "ci95_pages": interval(rows), "pages": pages,
            "by_kind": {k: [sum(r["found"] for r in rows if r["kind"] == k), sum(r["kind"] == k for r in rows)]
                        for k in kinds},
            "extra": extra, "missed": [r for r in rows if not r["found"]]}
    (EVIDENCE / "finder-table.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    lines = ["# Finding the math (DEV)", "", "Command: `.venv/bin/python -m engine.dev.finder_table`", "",
             f"DEV = {', '.join(DEV_DOCS)}: {result['rules']['labels']} labelled expressions on "
             f"{result['rules']['pages']} pages. Found = one region matches at least 80% of the label both ways. "
             "The interval resamples whole pages. These pages were used to find and fix mistakes, so this is a practice "
             "score. The frozen files decide.", "",
             "| Finder | Found | 95% interval | Same marks exactly | Regions with no label |", "|---|---|---|---|---|"]
    for f in FINDERS:
        r = result[f]
        lines.append(f"| {f} | {r['found']}/{r['labels']} = {r['found'] / r['labels']:.0%} | "
                     f"{r['ci95_pages'][0]:.0%} to {r['ci95_pages'][1]:.0%} | {r['exact']} | "
                     f"{sum(len(x) for x in r['extra'].values())} |")
    lines += ["", "| Kind | " + " | ".join(FINDERS) + " |", "|---|" + "---|" * len(FINDERS)]
    for k in result["rules"]["by_kind"]:
        lines.append(f"| {k} | " + " | ".join("{}/{}".format(*result[f]["by_kind"][k]) for f in FINDERS) + " |")
    kinds = Counter(r["kind"] for r in result["both"]["missed"])
    missed_on = {(r["doc"], r["id"].split("-")[0]) for r in result["both"]["missed"]}
    lines += ["", f"Still missed by \"both\": {dict(kinds)}.", "",
              "\"Regions with no label\" are not all false alarms: the publisher left some real equations unlabelled. "
              "They are listed in `finder-table.json`.", "",
              f"The missed ones are on: {', '.join(f'{d} {p}' for d, p in sorted(missed_on))}. That page is the reference sheet, whose letters are drawn as shapes with hidden "
              "machine-read text behind them. The engine does not read hidden text.", "",
              *holdout_lines(), "", *decision_lines()]
    (EVIDENCE / "FINDER.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
