"""bench/same_height.py: the second way to match a label to a reading (fh4 job 060). Made-up pages only."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bench import same_height
from bench.score import match_readings, overlap
from bench.worksheets_report import outcomes

SIZE = 12.0
STEP = 7.0                       # one letter every 7 points


def letters(text, x, base, first=0):
    """Upright letters with PyMuPDF-like boxes: from 3 points under the baseline to 9 over it."""
    return [SimpleNamespace(i=first + k, ch=ch, bbox=(x + STEP * k, base - 3, x + STEP * k + 6, base + 9), size=SIZE,
                            origin=(x + STEP * k, base), matrix=(SIZE, 0, 0, SIZE, x + STEP * k, base), visible=True)
            for k, ch in enumerate(text)]


def page(*glyph_lists, lines=()):
    return SimpleNamespace(page=1, glyphs=[g for gl in glyph_lists for g in gl], lines=list(lines))


def span(text, x):
    return x, x + STEP * (len(text) - 1) + 6


def engine_box(text, x, base):
    """The engine's box: baseline to cap height."""
    return [*span(text, x)[:1], base, span(text, x)[1], base + 0.7 * SIZE]


def label_box(text, x, base):
    """A label box measured another way: taller than the engine's, so they overlap just under 0.50."""
    return [*span(text, x)[:1], base - 6, span(text, x)[1], base + 12]


def row(i, box, speech="two x plus three equals seven", status="ok"):
    return {"doc": "d", "page": 1, "id": i, "bbox": box, "speech": speech, "status": status, "kind": "equation",
            "confidence": 1.0}


def rebuilt(rows, the_page):
    with patch.object(same_height, "read_pages", lambda data, pages: [the_page]):
        return same_height.with_same_height(rows, lambda doc: b"made up")


def results(labels, readings, the_page):
    rows, _ = outcomes(rebuilt(labels, the_page), rebuilt(readings, the_page), rule="same")
    return [(r["label"]["id"], r["reading"] and r["reading"]["id"]) for r in rows]


class SameHeightTests(unittest.TestCase):
    def test_boxes_measured_two_ways_are_matched_with_one_height(self):
        text = "2x+3=7"
        the_page = page(letters(text, 100, 500))
        label, reading = row("label", label_box(text, 100, 500)), row("reading", engine_box(text, 100, 500))
        self.assertLess(overlap(label["bbox"], reading["bbox"]), 0.5)
        self.assertEqual(outcomes([label], [reading])[0][0]["result"], "missed")       # the old rule, unchanged
        self.assertEqual(results([label], [reading], the_page), [("label", "reading")])
        new_label, new_reading = rebuilt([label, reading], the_page)
        self.assertEqual(new_label["bbox_same"], new_reading["bbox_same"])
        self.assertEqual(new_label["letters_same"], frozenset(range(6)))

    def test_a_label_is_never_matched_to_the_math_beside_it(self):
        left, right = "2x+3=7", "4y-1=11"
        x_right = span(left, 100)[1] + 3                                   # 3 points of gap only
        the_page = page(letters(left, 100, 500), letters(right, x_right, 500, first=10))
        label = row("label", label_box(left, 100, 500))
        beside = row("beside", engine_box(right, x_right, 500), speech="four y minus one equals eleven")
        self.assertEqual(results([label], [beside], the_page), [("label", None)])
        own = row("own", engine_box(left, 100, 500))
        self.assertEqual(results([label], [beside, own], the_page), [("label", "own")])

    def test_a_label_is_never_matched_to_the_line_under_it(self):
        text, under = "2x+3=7", "4y-1=11"
        the_page = page(letters(text, 100, 500), letters(under, 100, 486, first=10))   # 14 points between baselines
        label = row("label", label_box(text, 100, 500))
        below = row("below", engine_box(under, 100, 486), speech="four y minus one equals eleven")
        self.assertEqual(results([label], [below], the_page), [("label", None)])
        self.assertEqual(results([label], [below, row("own", engine_box(text, 100, 500))], the_page), [("label", "own")])

    def test_boxes_with_no_shared_letters_are_never_paired_even_when_they_overlap(self):
        label = {**row("label", [0, 0, 10, 10]), "bbox_same": [0, 0, 10, 10], "letters_same": frozenset({1, 2})}
        reading = {**row("reading", [0, 0, 10, 10]), "bbox_same": [0, 0, 10, 10], "letters_same": frozenset({3, 4})}
        self.assertEqual(outcomes([label], [reading], rule="same")[0][0]["result"], "missed")
        self.assertEqual(outcomes([label], [{**reading, "letters_same": frozenset({2, 3})}], rule="same")[0][0]["result"],
                         "right")

    def test_same_id_is_still_checked_against_the_neighbour_guard(self):
        label = {**row("e1", [0, 0, 10, 10]), "bbox_same": [0, 0, 10, 10], "letters_same": frozenset({1, 2})}
        reading = {**row("e1", [0, 0, 10, 10]), "bbox_same": [0, 0, 10, 10], "letters_same": frozenset({7, 8})}
        matched, _ = match_readings([label], [reading], box_of=same_height.same_box, may_pair=same_height.may_pair)
        self.assertEqual(matched, {})

    def test_a_box_with_no_letters_keeps_its_own_box(self):
        the_page = page(letters("2x+3=7", 100, 500))
        empty = row("empty", [300, 300, 340, 320])
        self.assertNotIn("bbox_same", rebuilt([empty], the_page)[0])
        self.assertEqual(results([empty], [row("r", [300, 300, 340, 320])], the_page), [("empty", "r")])

    def test_a_file_that_cannot_be_read_keeps_every_box(self):
        def broken(data, pages):
            raise ValueError("not a pdf")
        with patch.object(same_height, "read_pages", broken):
            rows = same_height.with_same_height([row("a", [0, 0, 10, 10])], lambda doc: b"")
        self.assertEqual(rows, [row("a", [0, 0, 10, 10])])

    def test_a_sign_hanging_from_its_baseline_keeps_its_own_box(self):
        root = SimpleNamespace(i=99, ch="√", bbox=(90, 488, 99, 500), size=SIZE, origin=(90, 500),
                               matrix=(SIZE, 0, 0, SIZE, 90, 500), visible=True)       # a TeX root sign: ink under it
        (number, box, middle), = same_height._letters(page([root]))
        self.assertEqual((number, box), (99, root.bbox))
        self.assertEqual(middle, (94.5, 494.0))

    def test_the_old_rule_is_the_default(self):
        label = {**row("label", [0, 0, 10, 10]), "bbox_same": [50, 50, 60, 60], "letters_same": frozenset({1})}
        reading = {**row("reading", [0, 0, 10, 10]), "bbox_same": [0, 0, 10, 10], "letters_same": frozenset({2})}
        self.assertEqual(match_readings([label], [reading]), ({0: 0}, 0))


if __name__ == "__main__":
    unittest.main()
