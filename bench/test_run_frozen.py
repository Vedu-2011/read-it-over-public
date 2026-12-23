import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench import run_frozen, score

COMMIT = "a" * 40


def write(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def fixtures(directory, doc):
    labels = [{"doc": doc, "split": "dev", "page": 1, "id": str(i), "speech": speech, "kind": "fraction"}
              for i, speech in enumerate(["1/2", "3/4", "2/3"], 1)]
    predictions = [{"doc": doc, "page": 1, "id": "1", "speech": "one over two", "status": "ok", "confidence": 1.0},
                   {"doc": doc, "page": 1, "id": "2", "speech": "one over four", "status": "ok", "confidence": 1.0},
                   {"doc": doc, "page": 1, "id": "3", "speech": None, "status": "cant_tell", "confidence": 0.0}]
    write(directory / "labels.jsonl", labels)
    write(directory / "predictions.jsonl", predictions)
    return directory / "predictions.jsonl", directory / "labels.jsonl"


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            run_frozen.main(list(argv))
            code = 0
        except SystemExit as exit_:
            code = exit_.code
    return code, out.getvalue(), err.getvalue()


class RunFrozenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.runs = self.dir / "RUNS.md"
        patcher = patch.object(score, "RUNS", self.runs)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_dev_run_prints_report_and_logs_nothing(self):
        predictions, labels = fixtures(self.dir, "ny2023g3")
        code, out, _ = call("--engine", "demo", "--engine-commit", COMMIT, str(predictions), str(labels),
                            "--resamples", "50")
        self.assertEqual(code, 0)
        self.assertIn(f"demo@{COMMIT}", out)
        self.assertIn("overall", out)
        self.assertFalse(self.runs.exists())

    def test_dev_run_may_repeat(self):
        predictions, labels = fixtures(self.dir, "ny2023g3")
        args = ["--engine", "demo", "--engine-commit", COMMIT, str(predictions), str(labels), "--resamples", "50"]
        self.assertEqual(call(*args)[0], 0)
        self.assertEqual(call(*args)[0], 0)

    def test_frozen_files_need_the_frozen_flag(self):
        sub = self.dir / "frozen"
        sub.mkdir()
        predictions, labels = fixtures(sub, "ny2024g3")
        code, _, err = call("--engine", "demo", "--engine-commit", COMMIT, str(predictions), str(labels))
        self.assertEqual(code, 2)
        self.assertIn("--frozen", err)

    def test_frozen_runs_once_per_engine_commit(self):
        predictions, labels = fixtures(self.dir, "ny2024g3")
        args = ["--frozen", "--engine", "demo", "--engine-commit", COMMIT, str(predictions), str(labels),
                "--resamples", "50"]
        code, out, _ = call(*args)
        self.assertEqual(code, 0)
        self.assertIn("overall", out)
        log = self.runs.read_text(encoding="utf-8")
        self.assertIn(f"Frozen engine demo@{COMMIT} · started", log)
        self.assertIn(f"Frozen engine demo@{COMMIT} · completed", log)
        self.assertNotIn("one over two", log)
        code, out, err = call(*args)
        self.assertEqual(code, 3)
        self.assertEqual(out, "")
        self.assertIn("already ran", err)

    def test_a_failed_frozen_run_still_uses_up_the_commit(self):
        predictions, labels = fixtures(self.dir, "ny2024g3")
        predictions.write_text("not json\n", encoding="utf-8")
        args = ["--frozen", "--engine", "demo", "--engine-commit", COMMIT, str(predictions), str(labels)]
        self.assertEqual(call(*args)[0], 2)
        self.assertIn("failed", self.runs.read_text(encoding="utf-8"))
        self.assertEqual(call(*args)[0], 3)

    def test_new_commit_or_engine_may_run(self):
        predictions, labels = fixtures(self.dir, "ny2024g3")
        base = ["--frozen", str(predictions), str(labels), "--resamples", "50"]
        self.assertEqual(call("--engine", "demo", "--engine-commit", COMMIT, *base)[0], 0)
        self.assertEqual(call("--engine", "demo", "--engine-commit", "b" * 40, *base)[0], 0)
        self.assertEqual(call("--engine", "other", "--engine-commit", COMMIT, *base)[0], 0)

    def test_bad_engine_or_commit_is_refused_before_logging(self):
        predictions, labels = fixtures(self.dir, "ny2024g3")
        for engine, commit in [("bad name", COMMIT), ("demo", "HEAD"), ("demo", "abc")]:
            code, _, _ = call("--frozen", "--engine", engine, "--engine-commit", commit,
                              str(predictions), str(labels))
            self.assertEqual(code, 2)
        self.assertFalse(self.runs.exists())


if __name__ == "__main__":
    unittest.main()
