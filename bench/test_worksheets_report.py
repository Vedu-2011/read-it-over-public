import unittest
from unittest import mock

from bench import worksheets_report as W


def label(i, speech="three over four", kind="fraction", page=1, doc="d1"):
    return {"doc": doc, "split": "dev3", "page": page, "id": f"e{i}", "bbox": [10 * i, 10, 10 * i + 8, 18],
            "speech": speech, "kind": kind}


def reading(i, speech="three over four", status="ok", confidence=0.9, page=1, doc="d1"):
    return {"doc": doc, "page": page, "id": f"r{i}", "bbox": [10 * i, 10, 10 * i + 8, 18], "status": status,
            "speech": speech if status == "ok" else None, "confidence": confidence}


class LooseWordingTest(unittest.TestCase):
    def test_times_before_parenthesis_and_negative_are_wording_only(self):
        self.assertEqual(W.loose("negative two times open parenthesis x close parenthesis"),
                         W.loose("minus two open parenthesis x close parenthesis"))

    def test_real_differences_stay_different(self):
        self.assertNotEqual(W.loose("ten y equals x"), W.loose("y equals x"))
        self.assertNotEqual(W.loose("two times three"), W.loose("two three"))


class OutcomesTest(unittest.TestCase):
    def test_each_label_gets_one_result_and_extras_are_counted(self):
        labels = [label(1), label(2, "x plus one", "other"), label(3, "negative two", "other"), label(4)]
        readings = [reading(1), reading(2, "x minus one"), reading(3, "minus two"), reading(9)]
        rows, extras = W.outcomes(labels, readings)
        self.assertEqual([r["result"] for r in rows], ["right", "wrong_ok", "wrong_ok", "missed"])
        self.assertEqual([r["wording_only"] for r in rows], [False, False, True, False])
        self.assertEqual(len(extras), 1)
        c = W.counts(rows)
        self.assertEqual((c["found"], c["right"], c["right_wording"], c["wrong_ok"], c["wrong_real"], c["missed"]),
                         (3, 1, 2, 2, 1, 1))

    def test_cant_tell_is_not_answered(self):
        rows, _ = W.outcomes([label(1)], [reading(1, status="cant_tell", confidence=0.2)])
        self.assertEqual(rows[0]["result"], "cant_tell")


class IntervalTest(unittest.TestCase):
    def test_interval_holds_the_estimate_and_skips_empty_documents(self):
        by_doc = {"a": dict.fromkeys(W.FIELDS, 0) | {"labels": 10, "found": 8, "right": 6, "right_wording": 6},
                  "b": dict.fromkeys(W.FIELDS, 0) | {"labels": 10, "found": 2, "right": 1, "right_wording": 1},
                  "empty": dict.fromkeys(W.FIELDS, 0)}
        got = W.intervals(by_doc)["found"]
        self.assertAlmostEqual(got["estimate"], 0.5)
        self.assertLessEqual(got["ci95"][0], 0.5)
        self.assertGreaterEqual(got["ci95"][1], 0.5)


class WorstCasesTest(unittest.TestCase):
    def test_real_wrong_first_then_one_miss_per_page_and_no_wording_only(self):
        labels = [label(1), label(2, "negative two", "other"), label(3), label(4), label(5, page=2)]
        readings = [reading(1, "one over four", confidence=0.95), reading(2, "minus two")]
        rows, _ = W.outcomes(labels, readings)
        picked = W.worst_cases({"rows": rows})
        self.assertEqual([r["label"]["id"] for r in picked], ["e1", "e3", "e5"])


class InputGuardTest(unittest.TestCase):
    def test_refuses_a_frozen_c_document(self):
        frozen = sorted(W.FROZEN_C_DOCS)[0]
        with mock.patch.object(W, "read_jsonl", return_value=[label(1, doc=frozen)]), \
                mock.patch.object(W.json, "loads", return_value=[{"doc": frozen, "page": 1}]), \
                mock.patch.object(W.Path, "read_text", return_value="[]"):
            with self.assertRaises(SystemExit):
                W.load_inputs()

    def test_refuses_upper_case_frozen_name_and_unlisted_document(self):
        for doc in (sorted(W.FROZEN_C_DOCS)[0].upper(), "not-in-the-csv"):
            with mock.patch.object(W, "read_jsonl", return_value=[label(1, doc=doc)]), \
                    mock.patch.object(W.json, "loads", return_value=[{"doc": doc, "page": 1}]), \
                    mock.patch.object(W.Path, "read_text", return_value="[]"):
                with self.assertRaises(SystemExit):
                    W.load_inputs()

    def test_accepts_the_real_dev3_inputs(self):
        labels, pages = W.load_inputs()
        self.assertEqual(len(labels), sum(p["labels"] for p in pages))


if __name__ == "__main__":
    unittest.main()
