import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from bench import score


def label(doc, i, speech, kind):
    return {"doc": doc, "page": 1, "id": i, "speech": speech, "kind": kind}


def prediction(doc, i, speech, confidence=0.95, status="ok"):
    return {"doc": doc, "page": 1, "id": i, "speech": speech,
            "status": status, "confidence": confidence}


class ScoreTests(unittest.TestCase):
    def test_counts_and_document_resampling(self):
        labels = [label("a", "1", "1/2", "fraction"), label("a", "2", "x squared", "exponent"),
                  label("b", "1", "2 and 1/2", "mixed number"), label("b", "2", "x equals 1", "equation"),
                  label("b", "3", "square root of 4", "root")]
        predictions = [prediction("a", "1", "one over two"), prediction("a", "2", "x cubed", confidence=.9),
                       prediction("b", "1", "2 and 2/3", confidence=.89),
                       prediction("b", "2", None, status="cant_tell"),
                       prediction("b", "4", "one")]
        result = score.score(labels, predictions)
        self.assertEqual(result, score.score(labels, predictions))
        self.assertEqual(result["seed"], 20261222)
        self.assertEqual(result["unmatched_predictions"], 1)
        rows = result["strata"]
        overall = rows["overall"]
        self.assertEqual((overall["eligible"], overall["answered"], overall["exact"]), (5, 3, 1))
        self.assertEqual(overall["accuracy_on_answered"]["estimate"], 1/3)
        self.assertEqual(overall["accuracy_on_answered"]["ci95"], [0, .5])
        self.assertEqual(overall["coverage"]["estimate"], 3/5)
        self.assertEqual(overall["coverage"]["ci95"], [1/3, 1])
        self.assertEqual(overall["wrong_confident"]["estimate"], 1)
        self.assertEqual(overall["wrong_confident"]["ci95"], [0, 2])
        self.assertEqual(rows["fraction"]["exact"], 1)
        self.assertEqual(rows["mixed number"]["wrong_confident_count"], 0)
        self.assertEqual(rows["exponent"]["wrong_confident_count"], 1)
        self.assertIsNone(rows["equation"]["accuracy_on_answered"]["estimate"])
        self.assertEqual(rows["root"]["coverage"]["estimate"], 0)

    def test_bbox_matching_is_one_to_one_and_checks_wrong_shared_id(self):
        labels = [dict(label("a", "1", "1/2", "fraction"), bbox=[0, 0, 10, 10]),
                  dict(label("a", "2", "2/3", "fraction"), bbox=[50, 0, 60, 10])]
        predictions = [dict(prediction("a", "1", "2/3"), bbox=[50, 0, 60, 10]),
                       dict(prediction("a", "3", "1/2"), bbox=[0, 0, 10, 10])]
        self.assertEqual(score.match_readings(labels, predictions), ({0: 1, 1: 0}, 0))

    def test_cli_refuses_frozen_path_before_opening(self):
        run = subprocess.run([sys.executable, "-m", "bench.score", "pred.jsonl", "frozen/labels.jsonl"],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("frozen input requires --frozen", run.stderr)

    def test_refuses_a_frozen_doc_under_an_unmarked_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "labels.jsonl"
            path.write_text(json.dumps(label("ny2024g4", "1", "1/2", "fraction")))
            with self.assertRaisesRegex(ValueError, "frozen input requires"):
                score.read_jsonl(path, label=True, frozen=False)

    def test_logs_frozen_attempt_before_opening_files(self):
        with tempfile.TemporaryDirectory() as tmp, (
                patch.object(score, "RUNS", Path(tmp) / "RUNS.md")
        ), patch.object(score.subprocess, "check_output", return_value="test-commit\n"), (
                patch.object(sys, "argv", ["score", "--frozen", "missing.jsonl", "frozen/labels.jsonl"])
        ):
            with self.assertRaises(SystemExit):
                score.main()
            log = score.RUNS.read_text()
            self.assertIn("test-commit", log)
            self.assertIn("started", log.splitlines()[0])
            self.assertIn("failed", log.splitlines()[1])


class FrozenCNames(unittest.TestCase):
    def test_frozen_c_document_names_count_as_frozen(self):
        from bench import score as s
        self.assertTrue(s.FROZEN_C_DOCS, "data/worksheets-files.csv should list FROZEN C documents")
        name = sorted(s.FROZEN_C_DOCS)[0]
        self.assertTrue(s.frozen_marker(name))
        self.assertFalse(s.frozen_marker("sm35-p9"))  # a DEV-3 document

