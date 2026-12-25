"""The table: what each reader got right, in the groups PLAN.md names.

    python -m bench.adaption.report            # prints it
    python -m bench.adaption.report --write    # also puts it in docs/evidence/ADAPTION.md, between the two marker lines

Offline. Prints counts and ranges only, never a label or a reply. A reader that has not run yet has an empty row.
"""
from __future__ import annotations

import argparse
import random
from collections import defaultdict
from pathlib import Path

from bench.adaption.pieces import SETS, all_pieces, right
from bench.adaption.run_model import DATA, READERS, held_out_rows, saved
from bench.score import SEED, percentile

REPORT = Path(__file__).resolve().parents[2] / "docs" / "evidence" / "ADAPTION.md"
START, END = "<!-- numbers from bench/adaption/report.py: start -->", "<!-- numbers from bench/adaption/report.py: end -->"
RESAMPLES = 2000
NAMES = {"app": "The app, as it ships (finds the math itself)", "rules": "The app's rules, given the box",
         "untrained": "Qwen 3.5 4B as it comes", "trained": "Qwen 3.5 4B trained with Adaption"}
NOT_RIGHT = "Not right in the app (main number)"
GROUPS = (NOT_RIGHT, "app said \"Can't tell\"", "app missed it", "app got it wrong", "Right in the app", "All pieces")


def redraw(units: list[tuple[str, int]], per_unit: bool = False) -> list[float]:
    """95% range of the mean of (document, value), whole documents redrawn. per_unit: every row is its own document."""
    by_doc = defaultdict(list)
    for i, (doc, value) in enumerate(units):
        by_doc[i if per_unit else doc].append(value)
    totals = [(sum(v), len(v)) for _, v in sorted(by_doc.items())]
    rng, means = random.Random(SEED), []
    for _ in range(RESAMPLES):
        drawn = rng.choices(totals, k=len(totals))
        means.append(sum(t for t, _ in drawn) / sum(n for _, n in drawn))
    means.sort()
    return [percentile(means, .025), percentile(means, .975)]


def share(units: list[tuple[str, int]], per_unit: bool = False) -> str:
    if not units:
        return "none"
    low, high = redraw(units, per_unit)
    count = sum(v for _, v in units)
    return f"{count} of {len(units)} = {100 * count / len(units):.0f}% ({100 * low:.0f}% to {100 * high:.0f}%)"


def in_group(piece: dict, group: str, wide: bool) -> bool:
    good = right(piece["app"], piece["label"], wide)
    return {"All pieces": True, "Right in the app": good, NOT_RIGHT: not good, "app missed it": piece["app_did"] == "missed",
            "app said \"Can't tell\"": piece["app_did"] == "can't tell",
            "app got it wrong": piece["app_did"] == "answered" and not good}[group]


def table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|---|" + "---:|" * (len(head) - 1), *("| " + " | ".join(r) + " |" for r in rows), ""]


def group_table(pieces: list[dict], readers: list[str], wide: bool) -> list[str]:
    rows = []
    for group in GROUPS:
        chosen = [p for p in pieces if in_group(p, group, wide)]
        cells = [share([(p["doc"], right(p[r], p["label"], wide)) for p in chosen]) if r in chosen[0] else "" for r in readers] if chosen else ["none"] * len(readers)
        rows.append([f"{group}, {len(chosen)} pieces", *cells])
    return table(["Pieces", *(NAMES[r] for r in readers)], rows)


def render(pieces: list[dict], held: list[dict], done: list[str]) -> str:
    """`done`: the models that have run. Their replies are in each row under the reader's name."""
    models = list(READERS)
    out = []
    for wide, title in ((False, "Right by the rule of `bench/score.py`"), (True, "The same with the project's wider wording list")):
        out += [f"### {title}", "", *group_table(pieces, ["rules", *models], wide)]
    out += ["### Every reader, by set (rule of `bench/score.py`)", ""]
    out += table(["Pieces", *NAMES.values()], [
        [title, *(share([(p["doc"], right(p[r], p["label"])) for p in pieces if p["set"] == title]) if r in pieces[0] else "" for r in NAMES)]
        for title, *_ in SETS.values()])
    out += ["### What a teacher would see on the \"Can't tell\" pieces", ""]
    unsure = [p for p in pieces if p["app_did"] == "can't tell"]
    out += table(["Reader", "Right words", "Wrong words", "Nothing"], [
        [NAMES[r], *([str(sum(right(p[r], p["label"]) for p in unsure)), str(sum(bool(p[r]) and not right(p[r], p["label"]) for p in unsure)),
                     str(sum(not p[r] for p in unsure))] if r in unsure[0] else ["", "", ""])] for r in ("rules", *models)])
    out += ["### Right in the app, but wrong or unread by the model", ""]
    good = [p for p in pieces if in_group(p, "Right in the app", False)]
    out += table(["Reader", "Would break"], [[NAMES[r], share([(p["doc"], not right(p[r], p["label"])) for p in good]) if r in done else ""] for r in models])
    out += ["### Held-out made-up rows (made like the training rows, not real pages)", ""]
    kinds = (("All rows", lambda h: True), ("Set normally", lambda h: not h["hard"]), ("Made hard", lambda h: bool(h["hard"])))
    out += table(["Rows", *(NAMES[r] for r in models)], [
        [name, *(share([("", right(h[r], h["label"])) for h in held if want(h)], per_unit=True) if r in done else "" for r in models)]
        for name, want in kinds])
    out += ["### What the training did", ""]
    if set(models) <= set(done):
        main = [p for p in pieces if in_group(p, NOT_RIGHT, False)]
        gain = [(p["doc"], right(p["trained"], p["label"]) - right(p["untrained"], p["label"])) for p in main]
        low, high = redraw(gain)
        out += [f"On the {len(main)} pieces that are not right in the app, trained minus untrained: {sum(v for _, v in gain):+d} pieces, "
                f"{100 * sum(v for _, v in gain) / len(gain):+.0f} points (95% range {100 * low:+.0f} to {100 * high:+.0f}). "
                + ("The range stays above zero, so training helped here." if low > 0 else "The range does not stay above zero, so I can't say training helped."), ""]
    else:
        out += ["Empty until the trained model has run.", ""]
    return "\n".join(out).rstrip() + "\n"


def with_answers(rows: list[dict], reader: str, answers: dict[str, dict]) -> list[dict]:
    """A copy of the rows with this reader's reply. A row that was never asked although it has a prompt stops the report."""
    missing = [r["key"] for r in rows if r["prompt"] and r["key"] not in answers]
    if missing:
        raise SystemExit(f"{reader}: {len(missing)} replies are missing; run bench.adaption.run_model again")
    return [{**r, reader: answers[r["key"]]["said"] if r["prompt"] else None} for r in rows]


def build() -> str:
    pieces, held, done = all_pieces(), held_out_rows(), []
    for reader in READERS:
        answers = saved(DATA / "run" / reader)
        if answers:
            pieces, held, done = with_answers(pieces, reader, answers), with_answers(held, reader, answers), [*done, reader]
    return render(pieces, held, done)


def write() -> None:
    """Prints the tables and puts them between the two marker lines of docs/evidence/ADAPTION.md."""
    text = build()
    print(text)
    before, rest = REPORT.read_text(encoding="utf-8").split(START)
    REPORT.write_text(f"{before}{START}\n\n{text}\n{END}{rest.split(END)[1]}", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        write()
    else:
        print(build())


if __name__ == "__main__":
    main()
