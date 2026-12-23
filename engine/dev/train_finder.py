"""Train the finder (engine/finder.py) and write engine/model/finder.json.

    .venv/bin/python -m engine.dev.train_finder                       # the shipped weights
    .venv/bin/python -m engine.dev.train_finder --hold-out 2023       # shortcut test: never sees 2023, scored on 2023

Data, split by DOCUMENT:
  TRAIN  made-up worksheet pages (seeds 1..) + Massachusetts 2021-2023 except the CAL documents
  CAL    made-up pages (seeds 10001..) + ma2023g7, g8, g10 -> picks the cut, and when to stop training
DEV (ma2024g10, NY 2023) is not touched here. Frozen files are never opened.

A Massachusetts mark is MATH when the publisher put it inside a math label, and PLAIN otherwise, with two exceptions
that are left out of training because nobody told us the answer:
  - marks inside any other description the publisher wrote (figures, lists, single numbers)
  - unlabelled marks near an operator, a fraction bar or a raised mark: the publisher skipped some real equations
The network's input never includes tags, descriptions or font names.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import time
from collections import defaultdict
from io import BytesIO
from pathlib import Path

import numpy as np
from pypdf import PdfReader

from data.fetch import ROOT, split_for
from data.pdf_tags import glyphs_for_tag, marked_glyphs, tagged_text
from engine.dev.labelmap import label_region
from engine.dev.worksheet import worksheet_page
from engine.finder import OPERATOR_TYPES, TYPE, TYPES, WEIGHTS, FinderModel, PageTokens
from engine.glyphs import read_pages
from engine.rules import PageMath

SEED = 20261223
YEARS, GRADES = (2021, 2022, 2023), (3, 4, 5, 6, 7, 8, 10)
CAL_DOCS = ("ma2023g7", "ma2023g8", "ma2023g10")
HIDDEN = (48, 24)
MATH, PLAIN, UNKNOWN = 1, 0, -1
NEAR_OPERATOR = 5          # unlabelled tokens this close to an unlabelled operator are left out
SIGNS = {TYPE[t] for t in OPERATOR_TYPES | {"radical"}}


# ------------------------------------------------------------------ rows

def page_rows(pt: PageTokens, math_ids: set[int], unknown_ids: set[int], complete: bool):
    y = np.full(len(pt.tokens), PLAIN)
    for k, t in enumerate(pt.tokens):
        share = sum(i in math_ids for i in t.glyphs) / len(t.glyphs)
        if share >= 0.5:
            y[k] = MATH
        elif share or any(i in unknown_ids for i in t.glyphs):
            y[k] = UNKNOWN
    if not complete:
        two_d = {i for s in pt.pm.power_seeds() for i in s}
        for bar in pt.pm.bars:
            found = pt.pm.fraction_seed(bar)
            two_d |= set(found[0]) if found else set()
        spread = []
        for k, t in enumerate(pt.tokens):
            if y[k] == PLAIN and (t.type in SIGNS or any(i in two_d for i in t.glyphs)):
                spread.append(k)
        for k in spread:
            for j in [k, *pt.left[k][:NEAR_OPERATOR], *pt.right[k][:NEAR_OPERATOR]]:
                if y[j] == PLAIN:
                    y[j] = UNKNOWN
    hot, dense = pt.features()
    return hot, dense, y


def massachusetts(doc: str):
    if split_for(doc) != "train":
        raise SystemExit(f"{doc} is not a training document")
    pdf = (ROOT / f"{doc}.pdf").read_bytes()
    labels = defaultdict(list)
    for line in (ROOT / "labels" / f"{doc}.jsonl").read_text().splitlines():
        lb = json.loads(line)
        labels[lb["page"]].append(lb)
    content = marked_glyphs(pdf)
    described = defaultdict(list)
    for tag in tagged_text(PdfReader(BytesIO(pdf))):
        if tag.alt is None:
            continue
        for page, glyphs in glyphs_for_tag(tag, content).items():
            glyphs = [g for g in glyphs if g["ch"].strip()]
            if glyphs:
                xs0, ys0, xs1, ys1 = zip(*(g["bbox"] for g in glyphs))
                described[page].append({"bbox": [min(xs0), min(ys0), max(xs1), max(ys1)], "glyphs": glyphs})
    rows = []
    for page in read_pages(pdf):
        pm = PageMath(page)
        math_ids = {i for lb in labels[page.page] for i in label_region(pm, lb)[0]}
        other = {i for d in described[page.page] for i in label_region(pm, d)[0]} - math_ids
        rows.append(page_rows(PageTokens(pm), math_ids, other, complete=False))
    return rows


def made_up(seeds):
    for s in seeds:
        page, ids = worksheet_page(s)
        yield page_rows(PageTokens(PageMath(page)), ids, set(), complete=True)


def stack(rows):
    hot, dense, y = (np.concatenate([r[k] for r in rows]) for k in range(3))
    keep = y != UNKNOWN
    return hot[keep], dense[keep], y[keep].astype(float)


# ------------------------------------------------------------------ the network

def train(rows, cal, epochs: int, seed: int = SEED, lr: float = 2e-3, batch: int = 256) -> dict:
    rng = np.random.default_rng(seed)
    hot, dense, y, weight = rows
    mean, std = dense.mean(axis=0), dense.std(axis=0) + 1e-6
    dense = (dense - mean) / std
    n_hot = hot.shape[1] * len(TYPES)
    sizes = (n_hot + dense.shape[1], *HIDDEN, 1)
    params = []
    for a, b in zip(sizes[:-1], sizes[1:]):
        params += [rng.normal(0, math.sqrt(2 / min(a, 60)), (a, b)) * (0.5 if a == sizes[0] else 1), np.zeros(b)]
    m, v = [np.zeros_like(p) for p in params], [np.zeros_like(p) for p in params]
    best, best_loss, step = None, float("inf"), 0
    for ep in range(epochs):
        order = rng.permutation(len(y))
        rate = lr * (1 if ep < epochs * 0.6 else 0.3 if ep < epochs * 0.85 else 0.1)
        for s in range(0, len(y), batch):
            idx = order[s:s + batch]
            x = np.zeros((len(idx), sizes[0]))
            np.put_along_axis(x, hot[idx], 1.0, axis=1)
            x[:, n_hot:] = dense[idx]
            hs = [x]
            for k in range(0, len(params), 2):
                h = hs[-1] @ params[k] + params[k + 1]
                hs.append(np.maximum(h, 0) if k + 2 < len(params) else h)
            p = 1 / (1 + np.exp(-np.clip(hs[-1][:, 0], -40, 40)))
            g = ((p - y[idx]) * weight[idx] / len(idx))[:, None]
            grads = [None] * len(params)
            for k in range(len(params) - 2, -1, -2):
                grads[k], grads[k + 1] = hs[k // 2].T @ g + 1e-4 * params[k], g.sum(axis=0)
                if k:
                    g = (g @ params[k].T) * (hs[k // 2] > 0)
            step += 1
            for j, grad in enumerate(grads):
                m[j] = 0.9 * m[j] + 0.1 * grad
                v[j] = 0.999 * v[j] + 0.001 * grad * grad
                params[j] -= rate * (m[j] / (1 - 0.9 ** step)) / (np.sqrt(v[j] / (1 - 0.999 ** step)) + 1e-8)
        out = {"mean": mean.round(5).tolist(), "std": std.round(5).tolist(), "cut": 0.5,
               "layers": [[params[k].round(4).tolist(), params[k + 1].round(4).tolist()]
                          for k in range(0, len(params), 2)]}
        q = np.clip(FinderModel(out).probs(cal[0], cal[1]), 1e-6, 1 - 1e-6)
        loss = float(-(cal[2] * np.log(q) + (1 - cal[2]) * np.log(1 - q)).mean())
        if loss < best_loss:
            best, best_loss = out, loss
        if ep % 5 == 0 or ep == epochs - 1:
            print(f"  epoch {ep:2d} CAL loss {loss:.4f}", flush=True)
    return best


def token_scores(model: FinderModel, data, cut: float) -> dict:
    said = model.probs(data[0], data[1]) >= cut
    true = data[2] == 1
    hit = int((said & true).sum())
    return {"math_tokens": int(true.sum()), "found": hit, "said_math": int(said.sum()),
            "recall": round(hit / max(1, int(true.sum())), 4), "precision": round(hit / max(1, int(said.sum())), 4)}


def pick_cut(model: FinderModel, data) -> float:
    def f1(cut):
        s = token_scores(model, data, cut)
        return 2 * s["recall"] * s["precision"] / max(1e-9, s["recall"] + s["precision"])
    return max((round(c, 2) for c in np.arange(0.1, 0.95, 0.05)), key=f1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=WEIGHTS)
    ap.add_argument("--made-up", type=int, default=400)
    ap.add_argument("--epochs", type=int, default=24)
    ap.add_argument("--hold-out", type=int, help="leave this whole year out of training and only score on it")
    a = ap.parse_args()
    logging.disable(logging.WARNING)
    t0 = time.time()
    docs = [f"ma{y}g{g}" for y in YEARS for g in GRADES]
    cal_docs = tuple(d for d in docs if d.startswith("ma2022g") and d[7:] in ("7", "8", "10")) if a.hold_out == 2023 \
        else CAL_DOCS
    train_docs = [d for d in docs if d not in cal_docs and not d.startswith(f"ma{a.hold_out}")]
    real = stack([r for d in train_docs for r in massachusetts(d)])
    fake = stack(list(made_up(range(1, a.made_up + 1))))
    weight = np.concatenate([np.ones(len(real[2])), np.full(len(fake[2]), 0.5)])
    weight[: len(real[2])][real[2] == 1] = 3.0       # math is rare on real pages
    rows = tuple(np.concatenate([p, q]) for p, q in zip(real, fake)) + (weight,)
    cal_real = stack([r for d in cal_docs for r in massachusetts(d)])
    cal_fake = stack(list(made_up(range(10001, 10061))))
    cal = tuple(np.concatenate([p, q]) for p, q in zip(cal_real, cal_fake))
    print(f"TRAIN {len(real[2])} real tokens ({int(real[2].sum())} math), {len(fake[2])} made-up "
          f"({int(fake[2].sum())} math); {time.time() - t0:.0f}s", flush=True)
    params = train(rows, cal, a.epochs)
    model = FinderModel(params)
    params["cut"] = pick_cut(model, cal_real)
    result = {"CAL real": token_scores(model, cal_real, params["cut"]),
              "CAL made-up": token_scores(model, cal_fake, params["cut"])}
    if a.hold_out:
        held = stack([r for d in docs if d.startswith(f"ma{a.hold_out}") for r in massachusetts(d)])
        result[f"HELD OUT {a.hold_out}"] = token_scores(model, held, params["cut"])
    params["meta"] = {"seed": SEED, "hidden": list(HIDDEN), "epochs": a.epochs, "made_up_pages": a.made_up,
                      "train_docs": train_docs, "cal_docs": list(cal_docs), "held_out_year": a.hold_out,
                      "real_tokens": len(real[2]), "real_math_tokens": int(real[2].sum()), "token_scores": result}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(params, separators=(",", ":")))
    print(json.dumps(result, indent=1))
    print(f"cut {params['cut']}; wrote {a.out} ({a.out.stat().st_size // 1024} KB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
