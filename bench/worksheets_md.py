"""Writes docs/evidence/WORKSHEETS.md from the numbers bench/worksheets_report.py computed. Every number comes from `data`."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

COMMAND = "~/Hackathons/ForgeHacks/.venv/bin/python -m bench.worksheets_report"
NAMES = {"rules": "Engine, rules (the app's default)", "model": "Engine, trained model"}


def pct(value) -> str:
    return "n/a" if value is None else f"{100 * value:.0f}%"


def ci(item) -> str:
    if not item["ci95"]:
        return pct(item["estimate"])
    return f"{pct(item['estimate'])} ({pct(item['ci95'][0])} to {pct(item['ci95'][1])})"


def cell(text) -> str:
    return str(text).replace("|", "\\|")


def intro(data, pages) -> list[str]:
    empty = sum(1 for p in pages if p["labels"] == 0)
    capped = sum(1 for p in pages if p["more"])
    return [
        "# Real worksheets (DEV-3): how the engine reads classroom files",
        "",
        f"Rebuild: `{COMMAND}` (about a minute). It writes this file, `worksheets.json` and the pictures in `worksheets/`.",
        "",
        "**This is DEV-3, a practice set. It is not a test result.** I looked at these numbers and may tune against them.",
        "FROZEN C, the other half of the same worksheet collection, is never run here (the script refuses its documents).",
        "",
        f"- {data['docs']} openly licensed worksheet and lesson PDFs, split by document from FROZEN C with a fixed seed "
        "(data/worksheets.csv has links, licenses, makers and sha256).",
        f"- {data['pages']} pages picked by seed; {empty} of them have no math I would label (they test false alarms) and {capped} "
        "have more than 15 expressions, so only the first 15 are labelled.",
        f"- {data['labels']} expressions, **AI labels, not human labels**: one Claude session labelled them from page pictures "
        "only, before the engine ran on them. Rules: data/LABELS.md. DEV-3 has one AI labeler; FROZEN C has two plus a settler.",
        f"- Engine: `engine.read(..., fraction_style=\"{data['fraction_style']}\")`, default finder, both modes. A reading counts "
        "as found when its box overlaps a label box by at least half (bench.score.match_readings).",
        f"- 95% intervals redraw whole documents ({data['resamples']} draws, seed {data['seed']}), so one long document cannot "
        "make them look tighter than they are.",
        "",
    ]


def totals(data, results) -> list[str]:
    out = [f"## Result over all {data['labels']} labels", "",
           "Each cell is a share of all labelled expressions, with the document-grouped 95% interval.", "",
           "| | " + " | ".join(NAMES[r["mode"]] for r in results) + " |",
           "|---|" + "---:|" * len(results)]
    rows = [("Found (a reading sits on the label)", "found"),
            ("Right, exact words after the scorer's normaliser", "right"),
            ("Right, also allowing wording-only differences (see below)", "right_wording"),
            ("Wrong but status ok, all", "wrong_ok"),
            ("Wrong but status ok, real errors (not wording)", "wrong_real"),
            ("Can't tell", "cant_tell"),
            ("Right, share of the ones it answered", "right_of_answered")]
    for title, key in rows:
        out.append(f"| {title} | " + " | ".join(ci(r["intervals"][key]) for r in results) + " |")
    out.append("| Counts: found / right / wrong ok / can't tell / missed | " + " | ".join(
        "{found} / {right} / {wrong_ok} / {cant_tell} / {missed}".format(**r["total"]) for r in results) + " |")
    out.append("| Readings that match no label: on pages with no math / on capped pages / elsewhere | " + " | ".join(
        "{on_pages_with_no_math} / {on_capped_pages} / {other}".format(**r["extras"]) for r in results) + " |")
    out += ["", "The official scorer (`bench.score.score`, same seed) on the same readings:", "",
            "| | accuracy on answered | coverage | wrong with confidence at least 0.9 |", "|---|---:|---:|---:|"]
    for r in results:
        s = r["official"]["strata"]["overall"]
        out.append(f"| {NAMES[r['mode']]} | {ci(s['accuracy_on_answered'])} | {ci(s['coverage'])} | "
                   f"{s['wrong_confident_count']} |")
    out += ["", "\"Wording-only\" uses engine/dev/wording.py plus two rules I added after seeing this output, applied to labels "
            "and engine alike: \"times open parenthesis\" = \"open parenthesis\", and \"negative\"/\"positive\" = "
            "\"minus\"/\"plus\". The DEV-3 labeler said \"three times open parenthesis\" and \"negative two\" where the page "
            "prints 3(...) and -2; the contract's spoken style says \"minus\" and adds no \"times\". So the strict row is "
            "harsher than the engine deserves, and the wording row is the fairer read. Both are shown.",
            "\"Elsewhere\" readings can be real math the labeling rule leaves out (bare numbers in a table, figure labels) "
            "or real false alarms; I did not sort all of them by eye.", ""]
    return out


def before_after(data, default) -> list[str]:
    """Job 050: the default engine before and after, and what each step moved. `before` and `steps` are saved files."""
    before = data["before"]
    now = default["intervals"]
    rows = [("Found", "found"), ("Right, exact words", "right"), ("Right, wording allowed", "right_wording"),
            ("Wrong but status ok, all", "wrong_ok"), ("Wrong but status ok, not wording", "wrong_real"),
            ("Can't tell", "cant_tell")]
    out = [f"## Before and after (rules, {data['labels']} labels)", "",
           "Before = the engine at the end of job 040 (saved in `before-050/`). After = this file. Same labels, same pages, same "
           "scorer. I looked at these pages while fixing, so this shows what the fixes did, not how a new worksheet will go.", "",
           "| | Before | After |", "|---|---:|---:|"]
    for title, key in rows:
        out.append(f"| {title} | {before['total'][key]}: {ci(before['intervals'][key])} | "
                   f"{default['total'][key]}: {ci(now[key])} |")
    out.append(f"| Missed | {before['total']['missed']} | {default['total']['missed']} |")
    out += ["", "| After step | Right, wording allowed | Can't tell | Missed | Wrong ok, not wording |", "|---|---:|---:|---:|---:|"]
    out += [f"| {s['step']} | {s['right_wording']} | {s['cant_tell']} | {s['missed']} | {s['wrong_real']} |" for s in data["steps"]]
    return out + [""]


def looked_at(data, default) -> list[str]:
    """The ones the scorer calls real errors, with what a look at the page picture showed."""
    seen = data["causes"]["wrong_looked_at"]
    wrong = [f"{r['label']['doc']} {r['label']['id']}" for r in default["rows"]
             if r["result"] == "wrong_ok" and not r["wording_only"]]
    if not wrong:
        return ["The scorer counts no real error with status ok.", ""]
    right = [w for w in wrong if w in seen]
    out = [f"The scorer counts {len(wrong)} real errors with status ok. I looked at the page picture for {len(right)} of them, and "
           f"in {'each one' if len(right) == len(wrong) else 'those'} the app's reading is what the page prints. I did not "
           "change the scorer or the labels, so the number above still counts them:", ""]
    out += [f"- {w}: {seen.get(w, 'NOT looked at yet; treat it as a real error')}." for w in wrong]
    return out + [""]


def causes(data, default) -> list[str]:
    """What is still missed or can't be told, counted by the cause sorted by hand in bench/worksheets-causes.json."""
    titles = {"missed": "Still missed", "cant_tell": "Still \"can't tell\""}
    out = ["## What is left, by cause", "",
           "Sorted by hand from the page pictures (`bench/worksheets-causes.json`); the counts are made by the script.", ""]
    for result, title in titles.items():
        left = {f"{r['label']['doc']} {r['label']['id']}" for r in default["rows"] if r["result"] == result}
        out += [f"**{title}: {len(left)}**", "", "| Cause | Count | What I do about it |", "|---|---:|---|"]
        for c in data["causes"][result]:
            here = left & set(c["labels"])
            left -= here
            if here:
                out.append(f"| {cell(c['cause'])} | {len(here)} | {cell(c['plan'])} |")
        if left:
            out.append(f"| Not sorted yet: {', '.join(sorted(left))} | {len(left)} | |")
        out.append("")
    return out


def by_document(result, meta, publishers, pages) -> list[str]:
    count = Counter(p["doc"] for p in pages)
    out = [f"## By document, default engine ({result['mode']})", "",
           "| Document | Publisher | Made with | Pages | Labels | Found | Right | Right, wording allowed | "
           "Wrong ok, real | Can't tell | Missed |", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for doc, c in result["by_doc"].items():
        out.append(f"| {doc} | {cell(publishers.get(doc, ''))} | {cell(meta.get(doc, {}).get('maker', ''))} | "
                   f"{count[doc]} | {c['labels']} | {c['found']} | {c['right']} | {c['right_wording']} | "
                   f"{c['wrong_real']} | {c['cant_tell']} | {c['missed']} |")
    return out + [""]


def describe(case) -> str:
    lb, rd = case["label"], case["reading"]
    said = ("nothing (not found)" if rd is None else f"can't tell ({rd.get('why')})" if rd["status"] != "ok"
            else f"\"{rd['speech']}\" (confidence {rd['confidence']})")
    return f"{lb['doc']} page {lb['page']}, {lb['kind']}. AI label: \"{lb['speech']}\". Engine said: {said}."


def worst(cases, images, repo: Path) -> list[str]:
    out = ["## The 10 worst cases (default engine)", "",
           "Ranked: real wrong-with-ok first (most confident first), then hard kinds (fraction, mixed number, power, root) "
           "it missed, then hard kinds it could not tell, then any kind; misses and can't tells show at most one per page. Green box = AI label, red box = the engine's reading.", ""]
    for n, (case, image) in enumerate(zip(cases, images, strict=True), 1):
        if image is None:
            out += [f"{n}. {cell(describe(case))}", "",
                    "   (No picture: this worksheet's license does not allow changed copies, and a crop with boxes is one.)", ""]
            continue
        rel = image.relative_to(repo / "docs" / "evidence")
        out += [f"{n}. {cell(describe(case))}", "", f"   ![case {n}]({rel})", ""]
    return out


def wrong_list(data) -> list[str]:
    out = ["## Wrong with status ok: the list for lane fh1", "",
           "Every case where the engine said ok and the words differ from the AI label. \"Wording only\" = yes means the "
           "difference goes away under the wording rules above.", "",
           "| Mode | Document | Page | Label id | Kind | AI label | Engine | Confidence | Wording only |",
           "|---|---|---:|---|---|---|---|---:|---|"]
    for w in data["wrong_ok"]:
        out.append(f"| {w['mode']} | {w['doc']} | {w['page']} | {w['label_id']} | {w['kind']} | {cell(w['label'])} | "
                   f"{cell(w['engine'])} | {w['confidence']} | {'yes' if w['wording_only'] else 'no'} |")
    return out + [""]


def no_text_line(d, t) -> str:
    if not d["labels_no_text"]:
        return (f"In this set every one of the {t['labels']} labelled expressions has text characters inside its box, so "
                "none is a picture.")
    return (f"{d['labels_no_text']} of {t['labels']} labelled expressions have no text character inside their box "
            "(a picture or paths).")


def misses(data, default) -> list[str]:
    none_found = [d for d, c in default["by_doc"].items() if c["labels"] and not c["found"]]
    unmapped = data["labels_with_unmapped_glyphs"]
    out = ["## Where it finds nothing", "",
           f"Documents with labelled math where the default engine gets no reading on any label: "
           f"{', '.join(none_found) or 'none'}. The causes are in the table above.", ""]
    if unmapped:
        out += ["Labels whose box holds a glyph that the engine's glyph reader (engine.glyphs) returns with no character. "
                "On orcca-p1 these are TeX Euler fonts (EURM10, EUFM10, EURM7) embedded as Type1 with no ToUnicode map and "
                "no /Encoding entry, so the characters live only in the embedded font's own encoding. pdfminer reads that "
                "encoding and returns characters for them, not always the right ones (it gives \"(0;30\" for the printed "
                "\"(0, 30)\"); the engine returns none. "
                "Falling back to the font's built-in encoding is the lead for lane fh1. I checked this on orcca-p1 page 219 "
                "only.", "",
                "| Document | Labels with such a glyph | Labels |", "|---|---:|---:|"]
        out += [f"| {doc} | {n} | {default['by_doc'][doc]['labels']} |" for doc, n in sorted(unmapped.items())]
        out.append("")
    return out


def share_words(part: int, whole: int) -> str:
    share = part / whole if whole else 0
    return "none" if part == 0 else "almost none" if share < 0.05 else f"{100 * share:.0f}%"


def slash_cases(cases) -> list[int]:
    """Worst-case numbers where the engine said "divided by" and the AI label did not."""
    return [n for n, c in enumerate(cases, 1) if c["reading"] and c["reading"].get("status") == "ok"
            and "divided by" in c["reading"]["speech"] and "divided by" not in c["label"]["speech"]]


def how_common(data) -> list[str]:
    t, d = data["how_common"]["tags"], data["how_common"]["detector"]
    status = t["status"]
    spoken = Counter(s["doc"] for s in t["spoken"])
    tagged_docs = sum(t["tagged_docs"].values())
    kinds = "\n".join(f"| {k} | {v['seen']} | {v['labels']} |" for k, v in d["labels_seen_by_kind"].items())
    return [
        "## How common is the problem in these files", "",
        "**Spoken words already in the PDF.** `data.spoken_tags` reads only the PDF structure tree (Alt and ActualText) and "
        "glyph positions, then asks for each labelled expression whether one tag covers it with spoken math words.",
        "",
        f"- {t['in_tagged_pdfs']} of {t['labels']} labelled expressions sit in a PDF that has a structure tree "
        f"({tagged_docs} of {len(t['tagged_docs'])} documents with labels).",
        f"- {status.get('spoken', 0)} of {t['labels']} are covered by a tag with spoken words"
        + (f" (all in {', '.join(f'{k} ({v})' for k, v in spoken.items())})" if spoken else "") + f". {status.get('none', 0)} have no Alt or ActualText touching them at "
        f"all; {status.get('partial', 0)} are touched by a tag that covers only part; {status.get('covered', 0)} are covered "
        "by a tag that only repeats the printed characters.",
        f"- So in these worksheets {share_words(status.get('spoken', 0), t['labels'])} of the labelled math has words a "
        "screen reader could say, even in tagged files. In the tags I looked at, most Alt and ActualText sits on single "
        "characters, words or line breaks, not on whole expressions.",
        "",
        "**The stored-order detector** (`data.audit_order`, the one behind data/HOW-COMMON.md) on the same pages:",
        "",
        f"- It flagged {d['candidates']} candidates ({', '.join(f'{v} {k}' for k, v in d['candidate_kinds'].items())}); "
        f"{d['candidates_with_alt']} had an Alt tag saying the right thing. {d['candidates_on_a_label']} sit inside a labelled "
        "expression; the rest sit outside every label (math the labeling rule leaves out, such as table cells, or the "
        "unlabelled part of a capped page). I did not sort those by eye.",
        "",
        "| Label kind | Labels with a flagged candidate inside | Labels |", "|---|---:|---:|", kinds, "",
        "What it can see: stacked numeric fractions drawn with a short rule, raised digits that the PDF stores without a "
        "power marker, radical signs drawn after or apart from what they cover, and inline equations whose characters are "
        "stored out of order. What it cannot see: math with nothing out of order (a plain \"3(x + 2)\" or \"-4\" reads fine "
        "in stored order, so it is not flagged, which is right), math drawn as a picture or as paths with no text, "
        "radicals drawn as vector paths it does not recognise, and whether a screen reader really says the words. "
        + no_text_line(d, t) + " A flagged candidate is a risk, not a "
        "measured failure; I did not open these files in a screen reader for this report.",
        "",
    ]


def limits(data, default, cases) -> list[str]:
    fixed = data["boxes_fixed"]
    docs = default["by_doc"]
    empty = sum(1 for c in docs.values() if not c["labels"])
    slash = slash_cases(cases)
    return [
        "## Limits", "",
        *([f"- {len(fixed)} label boxes ({', '.join(fixed)}) were drawn beside the math, not on it. I found "
           "them after the engine run (one showed up as a worst case) with a check for boxes holding no digit or math sign, "
           "and moved them onto the math using the PDF's word positions. Their words did not change."] if fixed else []),
        "- One AI labeler on DEV-3, no second opinion. Its wording choices (\"times\", \"negative\") show up as engine "
        "errors in the strict row.",
        f"- {data['labels']} expressions in {len(docs)} documents is small; the intervals are wide"
        + (f", and {empty} documents have no labelled math at all." if empty else "."),
        *([f"- Worst cases {', '.join(map(str, slash))} above say \"divided by\" where the AI label says \"over\"; the scorer "
           "counts that as wrong."] if slash else []),
        "- Capped pages: only the first 15 expressions are labelled, so readings on the rest count as \"no label\", not as "
        "wrong.",
        "- Pages are a seeded sample, not every page; a document with one odd layout can move the totals a lot.",
        "",
    ]


def render(data, results, cases, images, meta, publishers, pages, repo: Path) -> str:
    default = next(r for r in results if r["mode"] == data["default_mode"])
    parts = (intro(data, pages) + before_after(data, default) + totals(data, results) + looked_at(data, default)
             + causes(data, default) + by_document(default, meta, publishers, pages)
             + misses(data, default) + worst(cases, images, repo) + wrong_list(data) + how_common(data)
             + limits(data, default, cases))
    return "\n".join(parts).rstrip() + "\n"
