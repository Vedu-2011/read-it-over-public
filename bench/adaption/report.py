"""The table: what each reader got right, in the groups PLAN.md names.

    python -m bench.adaption.report            # prints it
    python -m bench.adaption.report --write    # also puts it in docs/evidence/ADAPTION.md, between the two marker lines

Offline. Prints counts and ranges, and at most six labels with the trained model's replies, picked by the rule in `examples`.
A reader that has not run yet has an empty row. Both models are read from the Colab runs; the first untrained run, on the Mac,
is only compared with the Colab one.
"""
from __future__ import annotations

import argparse
import random
from collections import Counter, defaultdict
from pathlib import Path

from bench.adaption.pieces import SETS, all_pieces, right
from bench.adaption.run_model import DATA, READERS, check_questions, held_out_rows, saved
from bench.score import SEED, percentile

REPORT = Path(__file__).resolve().parents[2] / "docs" / "evidence" / "ADAPTION.md"
START, END = "<!-- numbers from bench/adaption/report.py: start -->", "<!-- numbers from bench/adaption/report.py: end -->"
RESAMPLES = 2000
FOLDERS = {"untrained": "colab-untrained", "trained": "colab-trained", "mac": "untrained"}
EXAMPLES = 3
NAMES = {"app": "The app, as it ships (finds the math itself)", "rules": "The app's rules, given the box, only when sure",
         "shown": "The app's \"My guess\", as teachers see it today (finds the math itself)",
         "guess": "The app's own guess, given the box", "untrained": "Qwen 3.5 4B as it comes", "trained": "Qwen 3.5 4B trained with Adaption"}
MAC = "Qwen 3.5 4B as it comes, on the Mac"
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
        cells = [share([(p["doc"], right(p[r], p["label"], wide)) for p in chosen]) if r in pieces[0] else "" for r in readers]
        rows.append([f"{group}, {len(chosen)} pieces", *cells])
    return table(["Pieces", *(NAMES[r] for r in readers)], rows)


def set_table(pieces: list[dict], wide: bool) -> list[str]:
    readers = [r for r in NAMES if r != "shown"]                  # the shown guess is only about "Can't tell"
    sets = [(title, [p for p in pieces if p["set"] == title]) for title, *_ in SETS.values()]
    return table(["Pieces", *(NAMES[r] for r in readers)], [
        [title, *(share([(p["doc"], right(p[r], p["label"], wide)) for p in chosen]) if r in pieces[0] else "" for r in readers)]
        for title, chosen in [*sets, ("All three", pieces)]])


def unsure_table(pieces: list[dict], readers: list[str], wide: bool) -> list[str]:
    unsure, rows = [p for p in pieces if p["app_did"] == "can't tell"], []
    for r in readers:
        good = sum(right(p[r], p["label"], wide) for p in unsure) if r in pieces[0] else 0
        nothing = sum(not p[r] for p in unsure) if r in pieces[0] else 0
        rows.append([NAMES[r], *([str(good), str(len(unsure) - good - nothing), str(nothing)] if r in pieces[0] else [""] * 3)])
    return table(["Reader", "Right words", "Wrong words", "Nothing"], rows)


def break_table(pieces: list[dict], readers: list[str], wide: bool) -> list[str]:
    good = [p for p in pieces if in_group(p, "Right in the app", wide)]
    return table(["Reader", "Would break"], [
        [NAMES[r], share([(p["doc"], not right(p[r], p["label"], wide)) for p in good]) if r in pieces[0] else ""] for r in readers])


def held_table(held: list[dict], wide: bool) -> list[str]:
    kinds = (("All rows", lambda h: True), ("Set normally", lambda h: not h["hard"]), ("Made hard", lambda h: bool(h["hard"])))
    return table(["Rows", *(NAMES[r] for r in READERS)], [
        [name, *(share([("", right(h[r], h["label"], wide)) for h in held if want(h)], per_unit=True) if r in held[0] else "" for r in READERS)]
        for name, want in kinds])


def gain_lines(pieces: list[dict]) -> list[str]:
    """Trained minus untrained on the main number's pieces. The rule of bench/score.py decides; the wider one is beside it."""
    lines = []
    for wide, rule in ((False, "the rule of `bench/score.py`, which decides"), (True, "the wider wording list, groups included")):
        main = [p for p in pieces if in_group(p, NOT_RIGHT, wide)]
        gain = [(p["doc"], right(p["trained"], p["label"], wide) - right(p["untrained"], p["label"], wide)) for p in main]
        low, high = redraw(gain)
        lines.append(f"- By {rule}: {sum(v for _, v in gain):+d} of {len(gain)} pieces, {100 * sum(v for _, v in gain) / len(gain):+.0f} points "
                     f"(95% range {100 * low:+.0f} to {100 * high:+.0f}).")
        if not wide:
            lines.append("  The range stays above zero, so training helped here." if low > 0
                         else "  The range does not stay above zero, so I can't say training helped.")
    same = sum(p["trained"] == p["untrained"] for p in pieces if p["prompt"])
    return [*lines, f"- The two models gave the very same reply on {same} of the {sum(bool(p['prompt']) for p in pieces)} real pieces they were asked.", ""]


def machine_lines(pieces: list[dict], held: list[dict]) -> list[str]:
    """The untrained model on both machines. Nothing here is used in the other tables."""
    rows = [[f"{rule}: {group}", *(share([(p["doc"], right(p[r], p["label"], wide)) for p in pieces if in_group(p, group, wide)]) for r in ("mac", "untrained"))]
            for wide, rule in ((False, "Strict rule"), (True, "Wider wording")) for group in GROUPS]
    asked = [p for p in pieces if p["prompt"]]
    same = lambda items: f"{sum(i['mac'] == i['untrained'] for i in items)} of {len(items)}"
    return ["### The untrained model on two machines", "",
            f"The same untrained model gave the same reply, word for word, on the Mac and on Colab for {same(asked)} real pieces and {same(held)} made-up rows "
            "(a reply cut off at the token limit counts as no reply on both).", "",
            *table(["Pieces", MAC, NAMES["untrained"] + ", on Colab"], rows)]


def examples(pieces: list[dict]) -> list[str]:
    """The first 3 "Can't tell" pieces the trained model read right and the first 3 it read wrong, by the strict rule.
    Order: DEV-3, DEV-4, DEV-5; in a set, documents by name; in a document, the order of the label file. An empty reply is not
    an example. This rule was committed before the trained model answered anything."""
    asked = [p for p in pieces if p["app_did"] == "can't tell" and p["trained"]]
    good = [p for p in asked if right(p["trained"], p["label"])][:EXAMPLES]
    bad = [p for p in asked if not right(p["trained"], p["label"])][:EXAMPLES]
    cell = lambda words: " ".join((words or "(nothing)").split()).replace("|", "\\|")
    return ["### Six examples", "", "The first 3 \"Can't tell\" pieces the trained model read right and the first 3 it read wrong, by the strict rule: DEV-3 first, "
            "then DEV-4 and DEV-5, documents by name, pieces in the order of the label file.", "",
            *table(["File and piece", "Label", "Trained model", "The app's guess, given the box", "Right?"],
                   [[p["key"], cell(p["label"]), cell(p["trained"]), cell(p["guess"]), "yes" if p in good else "no"] for p in [*good, *bad]])]


def overlap_lines(pieces: list[dict]) -> list[str]:
    """Not in PLAN.md: written after the results were known. Does the trained model get other pieces right than the app's guesses do?"""
    unsure, rows = [p for p in pieces if p["app_did"] == "can't tell"], []
    for name, chosen, other in (("Main number, 'guess, given the box'", [p for p in pieces if in_group(p, NOT_RIGHT, False)], "guess"),
                                ("\"Can't tell\", 'guess, given the box'", unsure, "guess"), ("\"Can't tell\", 'My guess' as shown today", unsure, "shown")):
        pairs = [(p["doc"], right(p["trained"], p["label"]), right(p[other], p["label"])) for p in chosen]
        low, high = redraw([(doc, model - guess) for doc, model, guess in pairs])
        counts = [sum((model, guess) == want for _, model, guess in pairs) for want in ((True, True), (True, False), (False, True), (False, False))]
        rows.append([f"{name}, {len(chosen)} pieces", *map(str, counts), f"{counts[1] - counts[2]:+d} ({100 * low:+.0f} to {100 * high:+.0f} points)"])
    agree = [p for p in unsure if right(p["trained"], p["shown"] or "", True)]
    shown = [p for p in unsure if p["shown"]]
    good = lambda chosen: f"{sum(right(p['shown'], p['label']) for p in chosen)} of {len(chosen)}"
    top = Counter(p["doc"] for p in agree).most_common(1)
    where = f" {top[0][1]} of those {len(agree)} pieces come from one document, {top[0][0]}." if top else ""
    return ["### The trained model beside the app's guess (not in the plan, looked at after the results)", "",
            *table(["Pieces and which guess, strict rule", "Both right", "Only the model", "Only the guess", "Neither", "Model minus guess (95% range)"], rows),
            f"When the trained model says the same as \"My guess\" on a \"Can't tell\" piece (wider wording), the guess is right on {good(agree)}.{where} "
            f"When it says something else, the guess is right on {good([p for p in shown if p not in agree])}.", ""]


def render(pieces: list[dict], held: list[dict]) -> str:
    """Rows hold a model's replies under the reader's name once it has run; until then its cells are empty."""
    given_the_box, out = ["rules", "guess", *READERS], []
    wording = sum(right(p["app"], p["label"], True) and not right(p["app"], p["label"]) for p in pieces)
    for wide, title in ((False, "By the rule of `bench/score.py` (this one leads)"), (True, "The same tables with the project's wider wording list")):
        out += [f"### {title}", ""]
        if not wide:
            out += [f"{wording} of the pieces counted \"not right in the app\" here differ from the label only in wording (\"minus\" for \"negative\", a \"positive\" or \"times\" left out, \"over\" for a named fraction). "
                    "The wider tables below count those as right, for every reader.", ""]
        out += group_table(pieces, given_the_box, wide)
        out += ["What a teacher would see on the \"Can't tell\" pieces:", "", *unsure_table(pieces, ["shown", *given_the_box], wide)]
        out += ["Right in the app, but wrong or unread by the model:", "", *break_table(pieces, list(READERS), wide)]
        out += ["Every reader, by set:", "", *set_table(pieces, wide)]
        out += ["Held-out made-up rows (made like the training rows, not real pages):", "", *held_table(held, wide)]
    out += ["### What the training did", "", "Trained minus untrained, on the pieces of the main number:", ""] if set(READERS) <= set(pieces[0]) else ["### What the training did", ""]
    out += gain_lines(pieces) if set(READERS) <= set(pieces[0]) else ["Empty until the trained model has run.", ""]
    out += overlap_lines(pieces) if set(READERS) <= set(pieces[0]) else []
    out += examples(pieces) if "trained" in pieces[0] else []
    out += machine_lines(pieces, held) if {"mac", "untrained"} <= set(pieces[0]) else []
    return "\n".join(out).rstrip() + "\n"


def with_answers(rows: list[dict], reader: str, answers: dict[str, dict]) -> list[dict]:
    """A copy of the rows with this reader's reply. A row that was never asked although it has a prompt stops the report."""
    missing = [r["key"] for r in rows if r["prompt"] and r["key"] not in answers]
    if missing:
        raise SystemExit(f"{reader}: {len(missing)} replies are missing; run bench.adaption.run_model again")
    return [{**r, reader: answers[r["key"]]["said"] if r["prompt"] else None} for r in rows]


def build() -> str:
    pieces, held = all_pieces(), held_out_rows()
    for reader, name in FOLDERS.items():
        folder = DATA / "run" / name
        answers = saved(folder)
        if answers:
            check_questions(folder, pieces + held)
            pieces, held = with_answers(pieces, reader, answers), with_answers(held, reader, answers)
    return render(pieces, held)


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
