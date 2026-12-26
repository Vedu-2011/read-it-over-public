"""Training rows for the Adaption side test. MADE-UP MATH ONLY: no real worksheet or test page is used or uploaded.

    python -m bench.adaption.make_rows --out ~/Hackathons/_data/forge/adaption

Each row is one random expression, laid out by the same code that makes the practice pages (engine/dev/synth.py), so the
right words are known. About half are changed in ways that trip the app: marks stored out of order, a fraction with no
stored bar, slashed fractions, uneven gaps, a stray mark from the next word. The answer never changes, only the marks.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from bench.adaption.marks import prompt
from engine.dev import synth
from engine.dev.synth import F, I, N, O, R
from engine.speech import SpeechError, to_speech
from engine.tree import BLANK, leaf

TRAIN, HELD_OUT = 5000, 500
SEED = 20261225


class Trees(synth.Trees):
    """The practice pages' random math, plus things real worksheets have: negatives, blanks, capitals, commas, money."""

    def num(self, small=False):
        r = self.r
        if not small and r.random() < 0.05:
            return N(f"{r.randint(1, 99)},{r.randint(0, 999):03d}")
        return super().num(small)

    def atom(self):
        r = self.r
        k = r.random()
        if k < 0.05:
            return I(r.choice("ABCDPSTVhrstwz"))
        if k < 0.09:
            return R(O("("), O("\u2212"), self.num(True), O(")"))
        return super().atom()

    def term(self, depth):
        r = self.r
        k = r.random()
        if k < 0.10:                                   # 3x, 4x², 2(x + 5)
            tail = I(r.choice(synth.VARS))
            if r.random() < 0.35:
                tail = {"t": "sup", "b": tail, "e": N(str(r.randint(2, 5)))}
            elif r.random() < 0.3:
                return R(N(str(r.randint(2, 12))), O("("), self.atom(), self.op(), self.atom(), O(")"))
            return R(N(str(r.randint(2, 40))), tail)
        if k < 0.13:
            return R(O("$"), N(f"{r.randint(1, 60)}.{r.randint(0, 99):02d}"))
        return super().term(depth)

    def plain(self):
        """The short things most worksheets are made of: 3 × 1/3 = __, 4c + 4 = c + 10, 10³, 25%."""
        r = self.r
        small = lambda: N(str(r.randint(0, 20) if r.random() < 0.8 else r.randint(21, 150)))
        x = I(r.choice("xxxynabcdmkpt"))
        part = lambda: F(N(str(r.randint(1, 12))), N(str(r.randint(2, 12))))
        side = lambda: (R(small(), x) if r.random() < 0.5 else x) if r.random() < 0.5 else small()
        kind = r.randrange(7)
        if kind == 0:
            return part() if r.random() < 0.7 else {"t": "mixed", "w": N(str(r.randint(1, 9))), "f": part()}
        if kind == 1:
            return R(r.choice([small, part])(), self.op(), r.choice([small, part])(), O("="),
                     r.choice([small(), part(), leaf("text", BLANK, [])]))
        if kind == 2:
            return R(side(), self.op(), side(), O(r.choice("==<>\u2264\u2265")), side())
        if kind == 3:
            return {"t": "sup", "b": r.choice([small(), x]), "e": N(str(r.randint(2, 9)))}
        if kind == 4:
            return R(x, O("="), r.choice([small(), part(), R(O("\u2212"), small())]))
        if kind == 5:
            return R(small(), O("%")) if r.random() < 0.4 else R(small(), O("("), side(), self.op(), side(), O(")"))
        return R(small(), self.op(), small(), self.op(), small())

    def expression(self):
        r = self.r
        if r.random() < 0.45:
            return self.plain()
        tree = super().expression()
        if r.random() < 0.12:
            tree = R(*(tree["c"] if tree["t"] == "row" and tree["c"][-1]["t"] != "op" else [tree]))
            if not any(c["t"] == "op" and c["v"] in "=<>" for c in tree["c"]):
                tree = R(*tree["c"], O("="), leaf("text", BLANK, []))
        elif r.random() < 0.06:
            tree = R(O("\u2212"), *(tree["c"] if tree["t"] == "row" else [tree]))
        return tree


class Renderer(synth.Renderer):
    slash = 0.0

    def lay(self, node, size):
        if node["t"] == "text":
            wide = self.rng.randint(3, 8)
            out = synth.Lay(0, 0.72 * size, 0.0)
            step = synth.width(self.st.text, "_", size)
            out.glyphs = [("_", self.st.text, k * step, 0.0, size, node) for k in range(wide)]
            out.w = wide * step
            return out
        if node["t"] == "frac" and node["n"]["t"] == node["d"]["t"] == "num" and self.rng.random() < self.slash:
            small = size * self.rng.choice([1.0, 1.0, 0.7])
            up = 0.0 if small == size else 0.3 * size
            top, bot = self.lay(node["n"], small), self.lay(node["d"], small)
            line = synth.width(self.st.text, "/", size)
            parts = [top.shifted(0, up), synth.Lay(line, 0.72 * size, 0, [("/", self.st.text, 0.0, 0.0, size, node)]).shifted(top.w, 0),
                     bot.shifted(top.w + line, 0)]
            return synth.Lay(top.w + line + bot.w, up + 0.72 * small, 0.0, [g for p in parts for g in p.glyphs])
        return super().lay(node, size)


def one(rng: random.Random) -> tuple[str, str, list[str]] | None:
    """(prompt, words, what was made hard) for one random expression."""
    style = synth.Style.random(rng)
    draw = Renderer(style, rng)
    how = []
    if rng.random() < 0.5:
        how = rng.sample(["order", "no bar", "slash", "gaps", "stray"], rng.choice([1, 1, 2]))
    draw.slash = 1.0 if "slash" in how else 0.04
    tree = Trees(rng).expression()
    words = to_speech(tree)
    lay = draw.lay(tree, style.size)
    marks = [(c, x, y, synth.width(f, c, s), s) for c, f, x, y, s, _ in lay.glyphs]
    bars = [(a, b, y) for a, b, y, _, _ in lay.bars]
    over_root = [isinstance(n, tuple) for *_, n in lay.bars]
    if "no bar" in how:
        bars = [b for b, root in zip(bars, over_root) if root]
    if "gaps" in how:
        size = style.size
        marks = [(c, x + rng.uniform(-0.05, 0.05) * size, y + rng.uniform(-0.02, 0.02) * size, w, s) for c, x, y, w, s in marks]
    if "order" in how:                                  # whole runs swap places, the way drawing programs store them
        cuts = sorted(rng.sample(range(1, len(marks)), min(len(marks) - 1, rng.randint(1, 4)))) if len(marks) > 1 else []
        runs = [marks[a:b] for a, b in zip([0] + cuts, cuts + [len(marks)])]
        rng.shuffle(runs)
        marks = [m for run in runs for m in run]
    if "stray" in how:
        size, right = style.size, lay.w + rng.uniform(0.3, 0.9) * style.size
        c = rng.choice("?.,;")
        marks.append((c, right, 0.0, synth.width(style.text, c, size), size))
    if not 1 <= len(marks) <= 60:
        return None
    return prompt(marks, bars), words, how


def rows(count: int, seed: int, taken: set[str], repeats: int = 1) -> list[dict]:
    """`taken` is never used again. Inside the rows, the same words come at most `repeats` times, set differently."""
    rng, out, seen = random.Random(seed), [], Counter()
    while len(out) < count:
        try:
            made = one(rng)
        except (SpeechError, UnicodeEncodeError):
            continue
        if made is None or made[1] in taken or seen[made[1]] >= repeats:
            continue
        seen[made[1]] += 1
        out.append({"prompt": made[0], "completion": made[1], "hard": made[2]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    held = rows(HELD_OUT, SEED + 1, set())              # first, so no training row can repeat one of its answers
    train = rows(TRAIN, SEED, {r["completion"] for r in held}, repeats=3)
    with open(a.out / "train.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["prompt", "completion"])
        w.writerows([r["prompt"], r["completion"]] for r in train)
    (a.out / "heldout.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in held), encoding="utf-8")
    for name in ("train.csv", "heldout.jsonl"):
        print(name, hashlib.sha256((a.out / name).read_bytes()).hexdigest())
    print("changed to be hard:", sum(bool(r["hard"]) for r in train), "of", len(train))


if __name__ == "__main__":
    main()
