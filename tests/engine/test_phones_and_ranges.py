"""Job fh4 070: a phone number and a range or score with a spaced dash are not sums. Each line here once came back
"ok" with words like "... one hundred twenty three minus four thousand five hundred sixty seven" (wrong, and written
into the PDF). They must now be "can't tell" or not found; the real sums at the end must stay sure.

Lines are drawn three ways (one text run per line, one run per word as Word writes some lines, and Google Docs' Arial),
at two sizes, alone and as the last line under other text."""
import pytest

import engine
from .pdfmaker import make_pdf
from .test_adversary import HELVETICA_WIDTHS, HF
from .test_lookalikes import gdocs


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").replace("\u2013", "\x96")


def _width(s: str, size: float) -> float:
    return sum(HELVETICA_WIDTHS[ord(c) - 32] if ord(c) < 127 else 556 for c in s) * size / 1000


def _one_run(lines, size):
    ops = "".join(f"BT /F1 {size} Tf 72 {700 - 30 * k} Td ({_esc(s)}) Tj ET\n" for k, s in enumerate(lines))
    return make_pdf(ops.encode("latin-1"), HF)


def _word_runs(lines, size):
    ops = ""
    for k, s in enumerate(lines):
        x = 72.0
        for word in s.split(" "):
            if word:
                ops += f"BT /F1 {size} Tf {x:.2f} {700 - 30 * k} Td ({_esc(word)}) Tj ET\n"
            x += _width(word + " ", size)
    return make_pdf(ops.encode("latin-1"), HF)


def _google(lines, size):
    return gdocs(lines=lines, size=size)


LAYOUTS = [(b, size, where) for b in (_one_run, _word_runs, _google) for size in (10, 12) for where in ("alone", "last")]


def readings(line: str) -> list[tuple[str, str]]:
    out = []
    for build, size, where in LAYOUTS:
        lines = [line] if where == "alone" else ["Dear families,", "Thank you.", line]
        out += [(r["status"], r["speech"]) for r in engine.read(build(lines, size), "t")]
    return out


def sure(line: str) -> list[str]:
    return [speech for status, speech in readings(line) if status == "ok"]


PHONES = [
    "Phone (555) 123-4567", "Fax (555) 123-4568", "Phone (555) 123 - 4567", "Phone: (555) 123-4567", "Tel. (555) 123-4567",
    "Call us at (555) 123-4567", "(555)123-4567", "Phone ( 555 ) 123 - 4567", "Phone (555)-123-4567", "Phone [555] 123-4567",
    "Phone 1 (555) 123-4567", "Phone (555) 123-4567 x12", "(555) 123-4567 or (555) 765-4321", "Phone 555 - 123 - 4567",
    "Office (555) 123\u20134567",
]


@pytest.mark.parametrize("line", PHONES)
def test_a_phone_number_is_never_sure_math(line):
    assert sure(line) == []


FALLING = ["Hours 9 - 5", "Hours 9 \u2013 5", "Time 9 - 5", "Monday 9 - 5", "Lunch 12 - 1", "Score 21 - 14", "Mon - Fri 9 - 5",
           "Test A 7 - 4", "Score 3 - 2", "Open 8 \u2013 4", "Game 2 Final 35 - 28", "Phone 555 - 0123", "Room 12 - 3"]


@pytest.mark.parametrize("line", FALLING)
def test_a_spaced_dash_after_a_word_is_never_sure_subtraction(line):
    assert sure(line) == []


REAL = [("9 - 5 = 4", "nine minus five equals four"), ("1. 12 - 7", "twelve minus seven"), ("Solve: 9 - 5", "nine minus five"),
        ("Find 12 - 7", "twelve minus seven"), ("What is 9 - 5?", "nine minus five"), ("Hours 9 - 5 = 4", "nine minus five equals four"),
        ("Simplify 21 - 14", "twenty one minus fourteen"), ("Evaluate 12 - 1", "twelve minus one"), ("x = 9 - 5", "x equals nine minus five"),
        ("Compute 8 \u2013 4", "eight minus four"), ("12 - 7", "twelve minus seven"), ("Subtract 9 - 5", "nine minus five"),
        ("a. 9 - 5", "nine minus five"), ("2) 12 - 7", "twelve minus seven")]


@pytest.mark.parametrize("line,speech", REAL)
def test_real_subtraction_stays_sure(line, speech):
    got = sure(line)
    if speech is None:
        return                     # only that it does not crash
    assert got == [speech] * len(LAYOUTS), readings(line)
