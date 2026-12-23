"""The DEV table: one command, every method, counts and document-grouped 95% intervals.

    .venv/bin/python -m engine.dev.dev_table              # writes docs/evidence/DEV-TABLE.md and dev-table.json
    .venv/bin/python -m engine.dev.dev_table --pick-cut   # also picks the model's "Can't tell" cut on DEV and saves it

DEV = ma2024g10 (publisher labels) + the five NY 2023 grade 3 Question 16 fractions (bench/ny2023g3-dev.jsonl).
Every method reads the same label regions ("given where the math is"); the two "engine" rows also find the math
themselves and are matched to labels by box overlap. Scoring is bench.score (fh3's, official normaliser) and, as a
second column, the same scorer after the wording-only equivalences in engine/dev/wording.py, applied to labels and
every method alike. Trees are spoken in "over" style, because the publisher labels say "3 over 4".
The made-up TEST pages are scored separately and are not a real-world result. Frozen files are never opened.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from pathlib import Path

from bench.baselines import DEMO_LABELS, predict
from bench.score import frozen_path, read_jsonl, score
from data.fetch import ROOT as DATA_ROOT, source_path, split_for
from engine.check import check
from engine.dev.labelmap import label_region, roots_in
from engine.dev.synth import make_document
from engine.dev.wording import tolerant
from engine.glyphs import read_pages
from engine.reader import read
from engine.relations import WEIGHTS, ModelParser, default_model
from engine.rules import Box, PageMath, RegionParser, _span
from engine.speech import SpeechError, to_speech
from engine.tree import canonical

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "docs" / "evidence"
DEV_DOCS = ("ma2024g10", "ny2023g3")
SEED = 20261222
TEST_SEEDS = range(20001, 20081)
WRONG_COST = 3      # a wrong reading misleads a student; "Can't tell" only sends them to a person. Used to pick the cut.
HARD = ("fraction", "mixed number", "exponent", "root")
METHODS = ("stored_order", "layout_text", "rules_only", "rules_checker", "model_only", "model_checker",
           "engine_rules", "engine_model")
NAMES = {
    "stored_order": "Stored text (the PDF's own text order)",
    "layout_text": "Layout text (pdfminer reading order)",
    "rules_only": "Rules only (no checker, answers everything)",
    "rules_checker": "Rules + checker",
    "model_only": "Model only (no checker, answers everything)",
    "model_checker": "Model + checker + confidence cut",
    "engine_rules": "Engine end to end, rules (finds the math itself)",
    "engine_model": "Engine end to end, model (finds the math itself)",
}


# ------------------------------------------------------------------ inputs

def load_dev(doc: str) -> tuple[list[dict], bytes]:
    if split_for(doc) != "dev":
        raise SystemExit(f"{doc} is not a DEV document")
    label_path = DEMO_LABELS if doc == "ny2023g3" else DATA_ROOT / "labels" / f"{doc}.jsonl"
    pdf_path = source_path(DATA_ROOT, doc)
    if frozen_path(label_path) or frozen_path(pdf_path):
        raise SystemExit("DEV inputs resolve to a frozen path")
    labels = read_jsonl(label_path, label=True, frozen=False)
    if any(lb["doc"] != doc or lb.get("split") != "dev" for lb in labels):
        raise SystemExit(f"{doc}: expected DEV labels for this document")
    return labels, pdf_path.read_bytes()


def row(label: dict, speech: str | None, status: str, confidence: float, why: str | None = None) -> dict:
    ok = status == "ok" and bool(speech)
    return {"doc": label["doc"], "page": label["page"], "id": label["id"], "bbox": label["bbox"], "glyphs": [],
            "tree": None, "speech": speech if ok else None, "mathml": None, "status": "ok" if ok else "cant_tell",
            "why": None if ok else (why or "unknown_symbol"), "confidence": confidence if ok else 0.0}


def say(tree: dict) -> str | None:
    try:
        return to_speech(tree, "over")
    except (SpeechError, KeyError, ValueError, TypeError):
        return None


def region_box(pm: PageMath, gl: list[int], ln: list[int]) -> Box:
    box = _span(pm.box, gl)
    for k in ln:
        box = box.union(Box(*pm.page.lines[k].bbox))
    return box


def read_doc(doc: str, labels: list[dict], pdf: bytes, cut: float | None) -> tuple[dict, list[dict]]:
    """Predictions per method for one document, plus raw model rows (for picking the cut)."""
    out = {m: [] for m in METHODS}
    base = predict(pdf, labels, strip_alt=doc.startswith("ma"))
    out["stored_order"], out["layout_text"] = base["stored_order"], base["layout_text"]
    pages = sorted({lb["page"] for lb in labels})
    pms = {p.page: PageMath(p) for p in read_pages(pdf, pages)}
    parsers = {k: ModelParser(pm) for k, pm in pms.items()}
    raw = []
    for lb in labels:
        pm = pms[lb["page"]]
        gl, ln, _share = label_region(pm, lb)
        if not gl:
            for m in ("rules_only", "rules_checker", "model_only", "model_checker"):
                out[m].append(row(lb, None, "cant_tell", 0.0, "nothing_found"))
            continue
        box = region_box(pm, gl, ln)
        rtree = RegionParser(pm).parse(gl, ln, roots_in(pm, gl))
        rcheck = check(pm.page, gl, ln, rtree, box, "over")
        out["rules_only"].append(row(lb, say(rtree), "ok", 1.0))
        out["rules_checker"].append(row(lb, rcheck.speech, rcheck.status, 0.9 if rcheck.status == "ok" else 0.2,
                                        rcheck.why))
        got = parsers[lb["page"]].parse(gl, ln)
        mcheck = check(pm.page, gl, ln, got.tree, box, "over")
        out["model_only"].append(row(lb, say(got.tree), "ok", got.confidence))
        passed = mcheck.status == "ok" and (cut is None or got.confidence >= cut)
        out["model_checker"].append(row(lb, mcheck.speech, "ok" if passed else "cant_tell", got.confidence,
                                        mcheck.why or "low_confidence"))
        raw.append({"doc": doc, "id": lb["id"], "kind": lb["kind"], "confidence": got.confidence,
                    "check_ok": mcheck.status == "ok",
                    "exact": mcheck.speech is not None and tolerant(mcheck.speech) == tolerant(lb["speech"])})
    for mode in ("rules", "model"):
        readings = read(pdf, doc=doc, pages=pages, fraction_style="over", mode=mode)
        out[f"engine_{mode}"] = [{**r, "glyphs": [], "tree": None} for r in readings]
    return out, raw


# ------------------------------------------------------------------ the cut (DEV only)

def cut_curve(raw: list[dict]) -> list[dict]:
    cuts = sorted({0.0} | {round(r["confidence"], 4) for r in raw})
    curve = []
    for c in cuts:
        ans = [r for r in raw if r["check_ok"] and r["confidence"] >= c]
        exact = sum(r["exact"] for r in ans)
        curve.append({"cut": c, "answered": len(ans), "exact": exact, "wrong": len(ans) - exact,
                      "eligible": len(raw), "utility": exact - WRONG_COST * (len(ans) - exact)})
    return curve


def pick_cut(curve: list[dict]) -> float:
    best = max(curve, key=lambda p: (p["utility"], -p["cut"]))
    return best["cut"]


# ------------------------------------------------------------------ made-up TEST pages

def bootstrap(per_doc: list[tuple[int, int]], resamples: int = 2000) -> list[float] | None:
    rng = random.Random(SEED)
    vals = []
    for _ in range(resamples):
        pick = rng.choices(per_doc, k=len(per_doc))
        n = sum(t for _, t in pick)
        if n:
            vals.append(sum(r for r, _ in pick) / n)
    if not vals:
        return None
    vals.sort()
    return [round(vals[int(0.025 * (len(vals) - 1))], 4), round(vals[int(0.975 * (len(vals) - 1))], 4)]


def synthetic_test() -> dict:
    model = default_model()
    per = {"rules": [], "model": [], "model_checker_answered": [], "model_checker_exact": []}
    for s in TEST_SEEDS:
        pdf, exprs = make_document(s)
        pm = PageMath(read_pages(pdf, [1])[0])
        parser = ModelParser(pm, model)
        r_ok = m_ok = ans = ans_ok = 0
        for e in exprs:
            gl, ln, truth = e["glyph_ids"], e["line_ids"], canonical(e["tree"])
            rt = RegionParser(pm).parse(gl, ln, roots_in(pm, gl))
            r_ok += canonical(rt) == truth
            got = parser.parse(gl, ln)
            good = canonical(got.tree) == truth
            m_ok += good
            res = check(pm.page, gl, ln, got.tree, region_box(pm, gl, ln), "over")
            if res.status == "ok" and (model.cant_tell_cut is None or got.confidence >= model.cant_tell_cut):
                ans += 1
                ans_ok += good
        per["rules"].append((r_ok, len(exprs)))
        per["model"].append((m_ok, len(exprs)))
        per["model_checker_answered"].append((ans, len(exprs)))
        per["model_checker_exact"].append((ans_ok, ans))
    out = {}
    for k, v in per.items():
        out[k] = {"right": sum(a for a, _ in v), "of": sum(b for _, b in v), "ci95": bootstrap(v)}
    out["documents"] = len(TEST_SEEDS)
    out["expressions"] = out["rules"]["of"]
    return out


# ------------------------------------------------------------------ report

def scored(labels: list[dict], preds: dict, tolerant_words: bool) -> dict:
    def tw(rows):
        return [{**r, "speech": tolerant(r["speech"]) if r.get("speech") else r.get("speech")} for r in rows]
    lab = tw(labels) if tolerant_words else labels
    res = {}
    for m in METHODS:
        p = tw(preds[m]) if tolerant_words else preds[m]
        full = score(lab, p)
        hard_labels = [x for x in lab if x["kind"] in HARD]
        full["strata"]["hard (fraction, mixed, exponent, root)"] = score(hard_labels, p)["strata"]["overall"]
        res[m] = full
    return res


def fmt_ci(rec: dict) -> str:
    est, ci = rec["estimate"], rec["ci95"]
    if est is None:
        return "–"
    return f"{est:.1%} [{ci[0]:.0%}–{ci[1]:.0%}]" if ci else f"{est:.1%}"


def table(res: dict, stratum: str) -> list[str]:
    lines = ["| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong at ≥0.9 confidence |",
             "|---|---|---|---|---|"]
    for m in METHODS:
        s = res[m]["strata"][stratum]
        if not s["eligible"]:
            continue
        lines.append(f"| {NAMES[m]} | {s['answered']}/{s['eligible']} = {fmt_ci(s['coverage'])} | "
                     f"{s['exact']}/{s['answered']} = {fmt_ci(s['accuracy_on_answered'])} | "
                     f"{s['exact']}/{s['eligible']} | {s['wrong_confident_count']} |")
    return lines


def write_report(result: dict) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "dev-table.json").write_text(json.dumps(result, indent=1))
    off, tol, syn = result["official"], result["tolerant"], result["synthetic_test"]
    md = ["# DEV table (fh1 job 020)", "",
          f"Command: `.venv/bin/python -m engine.dev.dev_table`. Model weights: `engine/model/relations.json` "
          f"(seed {result['model_seed']}). \"Can't tell\" cut: **{result['cut']}** (picked on DEV only; see below).",
          "",
          f"DEV = {', '.join(DEV_DOCS)}: {result['eligible']} labelled expressions. Intervals are 95% bootstrap "
          "intervals that resample whole documents (seed 20261222, 2000 draws). With only two DEV documents "
          "these intervals are very rough: a resample can only be doc A, doc B, or both.",
          "", "Read me first:",
          "- \"Answered\" = the method gave words instead of \"Can't tell\". \"Exact\" = the words match the "
          "publisher's spoken label after normalising.",
          "- The publisher labels contain known errors (data/LABELS.md). They are kept as they are, so every "
          "method is marked wrong on them.",
          "- Rows 3 to 6 read the label's own region. The two engine rows also have to find the math, so they "
          "can miss a region entirely.", ""]
    for title, res in (("Official scorer (bench.normalize)", off),
                       ("Wording-tolerant scorer (engine/dev/wording.py; same labels, same methods)", tol)):
        md += [f"## {title}", ""]
        for stratum in ("overall", "hard (fraction, mixed, exponent, root)", "fraction", "exponent",
                        "mixed number", "equation"):
            if not any(res[m]["strata"].get(stratum, {}).get("eligible") for m in METHODS):
                continue
            md += [f"### {stratum}", ""] + table(res, stratum) + [""]
    md += ["## Rules vs model, plainly", "", result["verdict"], "",
           "- On these real DEV pages the model does NOT read more expressions right than the rules. Its Massachusetts "
           "training labels came from rules parses that matched the publisher, so on real pages it mostly learned the "
           "rules. Where it wins clearly is the made-up pages (exponents on numbers with two or more digits, nested "
           "fractions, roots), which are rare in DEV.",
           "- What the model adds on DEV is a confidence number. With the cut, model + checker gives fewer wrong "
           "answers for about the same number of right ones. But the cut was PICKED on DEV, so that row flatters the "
           "model. It needs the frozen run to confirm it.",
           "- The two engine rows answer far fewer labels. The engine only marks 2-D math (fractions, powers, roots) "
           "as a region, so most plain one-line equations in the labels have no matching region and count as not "
           "answered. That is a coverage gap, not wrong words.",
           "- Most misses that are left are layouts neither method reads yet (a fraction as an exponent, like 64 to "
           "the 1/3; dot products between fractions) and label wording that no scorer maps (\"xy\" vs \"x y\").",
           "- So the engine keeps \"rules\" as the default. The model is available with `--mode model`.", "",
           "## The \"Can't tell\" cut: coverage vs mistakes (DEV, model + checker, wording-tolerant)", "",
           f"Picked by: most exact answers minus {WRONG_COST}× wrong answers (a wrong reading misleads a student; "
           "\"Can't tell\" sends them to a person). Ties go to the lower cut.", "",
           "| Cut | Answered | Exact | Wrong |", "|---|---|---|---|"]
    for p in result["cut_curve_summary"]:
        md.append(f"| {p['cut']} | {p['answered']}/{p['eligible']} | {p['exact']} | {p['wrong']} |")
    md += ["", "## Made-up TEST pages (NOT a real-world result)", "",
           f"{syn['documents']} made-up pages (seeds 20001–20080, never trained or calibrated on), "
           f"{syn['expressions']} expressions. Exact = the whole tree matches the one that was drawn.", "",
           "| Method | Exact trees | 95% interval (by page) |", "|---|---|---|"]
    for k, name in (("rules", "Rules"), ("model", "Model"), ("model_checker_answered", "Model + checker: answered"),
                    ("model_checker_exact", "Model + checker: exact of answered")):
        r = syn[k]
        ci = f"{r['ci95'][0]:.1%}–{r['ci95'][1]:.1%}" if r["ci95"] else "–"
        md.append(f"| {name} | {r['right']}/{r['of']} = {r['right'] / max(r['of'], 1):.1%} | {ci} |")
    (EVIDENCE / "DEV-TABLE.md").write_text("\n".join(md) + "\n")


def verdict(off: dict, tol: dict) -> str:
    def ex(res, m):
        s = res[m]["strata"]["overall"]
        return s["exact"], s["answered"], s["eligible"], s["wrong_confident_count"]
    lines = []
    for label, res in (("Official scorer", off), ("Wording-tolerant", tol)):
        r, mo, rc, mc = ex(res, "rules_only"), ex(res, "model_only"), ex(res, "rules_checker"), ex(res, "model_checker")
        if mo[0] > r[0]:
            head = f"the model gets more exact ({mo[0]} vs {r[0]} of {r[2]})"
        elif mo[0] == r[0]:
            head = f"rules and model TIE ({r[0]} exact each of {r[2]})"
        else:
            head = f"the rules WIN ({r[0]} vs {mo[0]} exact of {r[2]})"
        lines.append(f"- {label}, answering everything: {head}. With the checker: rules {rc[0]} exact of {rc[1]} "
                     f"answered ({rc[3]} wrong at ≥0.9), model {mc[0]} exact of {mc[1]} answered ({mc[3]} wrong at ≥0.9).")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pick-cut", action="store_true", help="pick the cant_tell cut on DEV and save it in the weights")
    a = ap.parse_args()
    model = default_model()
    labels_all, preds_all, raw_all = [], {m: [] for m in METHODS}, []
    loaded = {doc: load_dev(doc) for doc in DEV_DOCS}
    if a.pick_cut:
        for doc, (labels, pdf) in loaded.items():
            raw_all += read_doc(doc, labels, pdf, None)[1]
        cut = pick_cut(cut_curve(raw_all))
        params = json.loads(WEIGHTS.read_text())
        params["cant_tell_cut"] = cut
        WEIGHTS.write_text(json.dumps(params, separators=(",", ":")))
        model.cant_tell_cut = cut
        print(f"picked cut {cut} on DEV and saved it to {WEIGHTS.name}")
        raw_all = []
    for doc, (labels, pdf) in loaded.items():
        preds, raw = read_doc(doc, labels, pdf, model.cant_tell_cut)
        labels_all += labels
        raw_all += raw
        for m in METHODS:
            preds_all[m] += preds[m]
    off, tol = scored(labels_all, preds_all, False), scored(labels_all, preds_all, True)
    curve = cut_curve(raw_all)
    marks = sorted({0.0, 0.5, 0.7, 0.8, 0.9, 0.95, model.cant_tell_cut or 0.0})
    summary = [min((p for p in curve if p["cut"] >= c), key=lambda p: p["cut"], default=curve[-1]) | {"cut": c}
               for c in marks]
    result = {"model_seed": model.meta.get("seed"), "cut": model.cant_tell_cut, "eligible": len(labels_all),
              "official": off, "tolerant": tol, "cut_curve": curve, "cut_curve_summary": summary,
              "synthetic_test": synthetic_test(), "verdict": verdict(off, tol),
              "per_expression_model": raw_all}
    write_report(result)
    print(result["verdict"])
    print(f"wrote {EVIDENCE / 'DEV-TABLE.md'}")


if __name__ == "__main__":
    main()
