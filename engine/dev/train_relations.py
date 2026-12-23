"""Train the relation model (engine/relations.py) and write engine/model/relations.json.

    .venv/bin/python -m engine.dev.train_relations            # about a few minutes on a laptop, seed fixed

Data, split by DOCUMENT (never by expression):
  TRAIN  made-up pages (synthetic seeds 1..SYN_TRAIN) + Massachusetts 2021-2023 except the CAL documents
  CAL    made-up pages (seeds 10001..) + ma2023g7, ma2023g8, ma2023g10 -> temperature and expression calibration only
  TEST   made-up pages (seeds 20001..) -> the separate made-up score in the DEV table (never called real-world)
DEV (ma2024g10 + the NY Q16 fractions) is not touched here. Frozen files are never opened.

Massachusetts pair labels are "silver": a label is used only when the rules parser's tree, read in "over" style,
matches the publisher's spoken text after normalising
(bench.normalize plus the wording-only equivalences in engine/dev/wording.py). Its structure gives the pair labels. Known publisher label
errors (data/LABELS.md) simply fail that match and are left out; nothing is corrected.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from engine.dev.labelmap import label_region, roots_in
from engine.dev.synth import make_document
from engine.glyphs import read_pages
from engine.relations import (N_FEATURES, REL, RELATIONS, WEIGHTS, ModelParser, RelationModel, near, pair_features,
                              region_marks, relations_from_tree)
from engine.rules import Box, PageMath, RegionParser
from engine.speech import SpeechError, to_speech
from engine.tree import canonical

from engine.dev.wording import tolerant

DATA = Path.home() / "Hackathons" / "_data" / "forge"
SEED = 20261222
SYN_TRAIN, SYN_CAL, SYN_TEST = 400, 80, 80
CAL_DOCS = ("ma2023g7", "ma2023g8", "ma2023g10")
MA_TRAIN = tuple(f"ma{y}g{g}" for y in (2021, 2022, 2023) for g in (3, 4, 5, 6, 7, 8, 10)
                 if f"ma{y}g{g}" not in CAL_DOCS)
CONTEXT = 1.5      # page glyphs within this many font sizes of an expression join it as "separate" distractors
HIDDEN = (64, 64)


# ------------------------------------------------------------------ pair rows

def pair_rows(pm: PageMath, glyph_ids, line_ids, rel_map: dict, context_ids=()) -> tuple[list, list]:
    """Features and relation index for every near ordered pair. Context marks only pair with expression marks."""
    ctx = set(context_ids)
    marks = region_marks(pm, sorted(set(glyph_ids) | ctx), line_ids)
    bars = [m.box for m in marks if m.kind == "bar"]
    X, y = [], []
    for a in marks:
        for b in marks:
            if a is b or (a.ref in ctx and b.ref in ctx and a.kind != "bar" and b.kind != "bar"):
                continue
            if not near(a, b):
                continue
            X.append(pair_features(a, b, bars))
            y.append(REL[rel_map.get((a.key, b.key), "separate")])
    return X, y


def context_glyphs(pm: PageMath, glyph_ids) -> list[int]:
    if not glyph_ids:
        return []
    box = pm.box[glyph_ids[0]]
    for i in glyph_ids[1:]:
        box = box.union(pm.box[i])
    size = max(pm.g(i).size for i in glyph_ids)
    pad = CONTEXT * size
    have = set(glyph_ids)
    out = []
    for g in pm.page.glyphs:
        if g.i in have or not g.ch or not g.ch.strip():
            continue
        b = pm.box[g.i]
        if b.x1 >= box.x0 - pad and b.x0 <= box.x1 + pad and b.y1 >= box.y0 - 0.5 * size and b.y0 <= box.y1 + 0.5 * size:
            out.append(g.i)
    return out


# ------------------------------------------------------------------ sources

def synthetic_doc(seed: int):
    """[(pm, glyph_ids, line_ids, truth_tree)] for one made-up page."""
    pdf, exprs = make_document(seed)
    pm = PageMath(read_pages(pdf, [1])[0])
    return [(pm, e["glyph_ids"], e["line_ids"], e["tree"]) for e in exprs]


def _over(tree: dict) -> str | None:
    try:
        return tolerant(to_speech(tree, "over"))
    except (SpeechError, KeyError, ValueError, TypeError):
        return None


def ma_doc(doc: str):
    """[(pm, glyph_ids, line_ids, tree or None, label)] — tree only when the rules parse matches the publisher."""
    labels = [json.loads(x) for x in (DATA / "labels" / f"{doc}.jsonl").read_text().splitlines() if x.strip()]
    pages = {p.page: PageMath(p) for p in read_pages((DATA / f"{doc}.pdf").read_bytes(),
                                                       sorted({lb["page"] for lb in labels}))}
    out = []
    for lb in labels:
        pm = pages[lb["page"]]
        gl, ln, share = label_region(pm, lb)
        tree = None
        if share == 1.0 and gl:
            t = RegionParser(pm).parse(gl, ln, roots_in(pm, gl))
            if _over(t) == tolerant(lb["speech"]):
                tree = t
        out.append((pm, gl, ln, tree, lb))
    return out


# ------------------------------------------------------------------ the network

def train_mlp(X: np.ndarray, y: np.ndarray, seed: int, epochs: int = 30, lr: float = 2e-3, batch: int = 512):
    rng = np.random.default_rng(seed)
    mean, std = X.mean(axis=0), X.std(axis=0) + 1e-6
    Xn = (X - mean) / std
    sizes = (X.shape[1], *HIDDEN, len(RELATIONS))
    W = [rng.normal(0, math.sqrt(2 / a), (a, b)) for a, b in zip(sizes[:-1], sizes[1:])]
    B = [np.zeros(b) for b in sizes[1:]]
    counts = np.bincount(y, minlength=len(RELATIONS)).astype(float)
    cw = 1 / np.sqrt(np.maximum(counts, 1))
    cw = cw / (cw * counts).sum() * counts.sum()
    m = [np.zeros_like(p) for p in W + B]
    v = [np.zeros_like(p) for p in W + B]
    step = 0
    n = len(y)
    for ep in range(epochs):
        order = rng.permutation(n)
        total = 0.0
        for s in range(0, n, batch):
            idx = order[s:s + batch]
            xb, yb = Xn[idx], y[idx]
            hs = [xb]
            h = xb
            for k in range(len(W)):
                h = h @ W[k] + B[k]
                if k < len(W) - 1:
                    h = np.maximum(h, 0)
                hs.append(h)
            z = h - h.max(axis=1, keepdims=True)
            p = np.exp(z)
            p /= p.sum(axis=1, keepdims=True)
            wt = cw[yb]
            total += float(-(wt * np.log(p[np.arange(len(yb)), yb] + 1e-12)).sum())
            g = p.copy()
            g[np.arange(len(yb)), yb] -= 1
            g *= wt[:, None] / len(yb)
            grads_w, grads_b = [None] * len(W), [None] * len(W)
            for k in range(len(W) - 1, -1, -1):
                grads_w[k] = hs[k].T @ g + 1e-5 * W[k]
                grads_b[k] = g.sum(axis=0)
                if k:
                    g = (g @ W[k].T) * (hs[k] > 0)
            step += 1
            rate = lr * (0.5 if ep >= epochs * 0.6 else 1.0) * (0.4 if ep >= epochs * 0.85 else 1.0)
            for j, (param, grad) in enumerate(zip(W + B, grads_w + grads_b)):
                m[j] = 0.9 * m[j] + 0.1 * grad
                v[j] = 0.999 * v[j] + 0.001 * grad * grad
                mh, vh = m[j] / (1 - 0.9 ** step), v[j] / (1 - 0.999 ** step)
                param -= rate * mh / (np.sqrt(vh) + 1e-8)
        if ep % 5 == 0 or ep == epochs - 1:
            print(f"  epoch {ep:2d} weighted loss {total / n:.4f}", flush=True)
    return {"mean": mean.tolist(), "std": std.tolist(),
            "layers": [[w.round(5).tolist(), b.round(5).tolist()] for w, b in zip(W, B)]}


def fit_temperature(model: RelationModel, X: np.ndarray, y: np.ndarray) -> float:
    z = model.logits(X)
    best, best_nll = 1.0, float("inf")
    for t in np.exp(np.linspace(math.log(0.3), math.log(5), 60)):
        s = z / t
        s = s - s.max(axis=1, keepdims=True)
        nll = float(-(s[np.arange(len(y)), y] - np.log(np.exp(s).sum(axis=1))).mean())
        if nll < best_nll:
            best, best_nll = float(t), nll
    return best


def fit_platt(rows: list[tuple[float, int, int]], seed: int) -> list[float]:
    """Logistic regression of 'tree right' on [logit(min_p), log(1+n)] by plain gradient descent."""
    if not rows or len({r[2] for r in rows}) < 2:
        return [1.0, 0.0, 0.0]
    X = np.array([[math.log(min(max(p, 1e-6), 1 - 1e-6) / (1 - min(max(p, 1e-6), 1 - 1e-6))), math.log(1 + n)]
                  for p, n, _ in rows])
    y = np.array([r[2] for r in rows], dtype=float)
    w = np.zeros(3)
    A = np.hstack([X, np.ones((len(X), 1))])
    for _ in range(4000):
        p = 1 / (1 + np.exp(-(A @ w)))
        w -= 0.1 * (A.T @ (p - y) / len(y) + 1e-4 * np.r_[w[:2], 0])
    return [round(float(v), 5) for v in w]


# ------------------------------------------------------------------ main

def collect(seeds, ma_docs, log: str):
    X, y, n_expr, n_ma = [], [], 0, 0
    for s in seeds:
        for pm, gl, ln, tree in synthetic_doc(s):
            a, b = pair_rows(pm, gl, ln, relations_from_tree(tree), context_glyphs(pm, gl))
            X += a
            y += b
            n_expr += 1
    for doc in ma_docs:
        for pm, gl, ln, tree, _lb in ma_doc(doc):
            if tree is None:
                continue
            a, b = pair_rows(pm, gl, ln, relations_from_tree(tree), context_glyphs(pm, gl))
            X += a
            y += b
            n_ma += 1
    print(f"{log}: {n_expr} made-up expressions, {n_ma} Massachusetts expressions, {len(y)} pairs", flush=True)
    return np.asarray(X, dtype=float).reshape(-1, N_FEATURES), np.asarray(y, dtype=int), n_expr, n_ma


def expression_rows(model: RelationModel, seeds, ma_docs) -> tuple[list, dict]:
    """(min_p, n_decisions, right) for calibration, and counts of right/total per source."""
    rows, tally = [], {"synthetic": [0, 0], "massachusetts": [0, 0]}
    for s in seeds:
        for pm, gl, ln, tree in synthetic_doc(s):
            r = ModelParser(pm, model).parse(gl, ln)
            ok = int(canonical(r.tree) == canonical(tree))
            rows.append((r.min_p, r.n_decisions, ok))
            tally["synthetic"][0] += ok
            tally["synthetic"][1] += 1
    for doc in ma_docs:
        for pm, gl, ln, _tree, lb in ma_doc(doc):
            if not gl:
                continue
            r = ModelParser(pm, model).parse(gl, ln)
            ok = int(_over(r.tree) == tolerant(lb["speech"]))
            rows.append((r.min_p, r.n_decisions, ok))
            tally["massachusetts"][0] += ok
            tally["massachusetts"][1] += 1
    return rows, tally


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=WEIGHTS)
    ap.add_argument("--syn-train", type=int, default=SYN_TRAIN)
    ap.add_argument("--epochs", type=int, default=30)
    a = ap.parse_args()
    t0 = time.time()
    X, y, n_syn, n_ma = collect(range(1, a.syn_train + 1), MA_TRAIN, "TRAIN")
    print("  relation counts:", dict(zip(RELATIONS, np.bincount(y, minlength=len(RELATIONS)).tolist())))
    params = train_mlp(X, y, SEED, epochs=a.epochs)
    model = RelationModel(params)
    Xc, yc, _, _ = collect(range(10001, 10001 + SYN_CAL), CAL_DOCS, "CAL")
    acc_before = float((model.logits(Xc).argmax(axis=1) == yc).mean())
    params["temperature"] = round(fit_temperature(model, Xc, yc), 4)
    model = RelationModel(params)
    rows, tally = expression_rows(model, range(10001, 10001 + SYN_CAL), CAL_DOCS)
    params["expr_calibration"] = fit_platt(rows, SEED)
    params["cant_tell_cut"] = None   # picked on DEV only, by engine.dev.dev_table --pick-cut
    params["meta"] = {
        "seed": SEED, "hidden": list(HIDDEN), "epochs": a.epochs, "relations": list(RELATIONS),
        "train": {"synthetic_docs": a.syn_train, "synthetic_expressions": n_syn, "massachusetts_docs": list(MA_TRAIN),
                  "massachusetts_expressions": n_ma, "pairs": int(len(y))},
        "cal": {"synthetic_seeds": [10001, 10000 + SYN_CAL], "massachusetts_docs": list(CAL_DOCS),
                "pair_accuracy": round(acc_before, 4), "expressions_right": tally},
        "test_synthetic_seeds": [20001, 20000 + SYN_TEST],
        "train_seconds": round(time.time() - t0, 1),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(params, separators=(",", ":")))
    print(f"CAL pair accuracy {acc_before:.4f}, temperature {params['temperature']}, "
          f"expressions right {tally}, calibration {params['expr_calibration']}")
    print(f"wrote {a.out} ({a.out.stat().st_size // 1024} KB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
