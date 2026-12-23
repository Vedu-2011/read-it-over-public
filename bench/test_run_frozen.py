import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench import frozen_sets as sets
from bench import run_frozen, score
from engine.reader import STOPPED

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
        self.assertIn("right, wording allowed", out)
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
        self.assertIn("right, wording allowed", out)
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


class WholeSetTests(unittest.TestCase):
    """bench/frozen_sets.py on made-up files. No test here may touch the real frozen folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        patcher = patch.object(score, "RUNS", self.root / "RUNS.md")
        patcher.start()
        self.addCleanup(patcher.stop)

    def group(self, rows, docs=("one", "two")):
        shas = {}
        for doc in docs:
            data = f"not really a pdf {doc}".encode()
            (self.root / f"{doc}.pdf").write_bytes(data)
            shas[doc] = hashlib.sha256(data).hexdigest()
        write(self.root / "final.jsonl", rows)
        return sets.TestSet("C", "made up", self.root, shas, self.root / "final.jsonl")

    @staticmethod
    def label(doc="one", id="1", **more):
        return {"doc": doc, "split": "frozen_c", "page": 1, "id": id, "speech": "3 over 4", "kind": "fraction",
                "bbox": [10, 10, 30, 40], **more}

    @staticmethod
    def reading(doc, **more):
        return {"doc": doc, "page": 1, "id": "1", "bbox": [10, 10, 30, 40], "speech": "3 over 4", "status": "ok",
                "confidence": 1.0, "latex": "not kept", **more}

    def go(self, group, engine=None, tag="rules@" + COMMIT):
        engine = engine or (lambda data, doc, **_: [self.reading(doc)])
        out = io.StringIO()
        with patch.object(sets, "read", engine), contextlib.redirect_stdout(out):
            run_frozen.run_sets([group], tag, "rules", self.root / "runs", self.root / "evidence")
        return out.getvalue()

    def test_label_file_is_read_without_silly_stops(self):
        group = self.group([self.label(kind="mixed_number"), self.label(id="2", kind="angle"), self.label(id="2"),
                            self.label(id="4", bbox=None), self.label(id="5", speech="")])
        inputs = sets.load(group)
        self.assertEqual([lb["kind"] for lb in inputs.labels], ["mixed number", "other", "fraction"])
        self.assertEqual([lb["id"] for lb in inputs.labels], ["1", "2", "2-line3"])
        self.assertEqual([n.split()[0] for n in inputs.notes], ["1", "2"])

    def test_wrong_or_missing_files_stop_before_the_engine_and_use_nothing_up(self):
        group = self.group([self.label()])
        (self.root / "one.pdf").write_bytes(b"another file")
        with self.assertRaisesRegex(ValueError, "sha256"):
            self.go(group)
        self.assertFalse(score.RUNS.exists() and "started" in score.RUNS.read_text())
        (self.root / "one.pdf").unlink()
        with self.assertRaisesRegex(ValueError, "not there"):
            sets.load(group)
        with self.assertRaisesRegex(ValueError, "not in this set"):
            sets.load(self.group([self.label("three")]))
        (self.root / "final.jsonl").write_text('{"speech": "SECRET words"\n')
        with self.assertRaises(ValueError) as caught:
            sets.load(group)
        self.assertNotIn("SECRET", str(caught.exception))

    def test_every_number_is_printed_and_saved_with_the_commit(self):
        group = self.group([self.label(), self.label("two")])
        out = self.go(group, lambda data, doc, **_: [self.reading(doc, speech="3 over 4" if doc == "one" else "SECRET 9")])
        for words in ("found", "right, wording allowed", "right, word for word", "can't tell", "missed", "wrong but said ok",
                      "95% range (whole documents redrawn)", f"rules@{COMMIT}", "0.0% to 100.0%"):
            self.assertIn(words, out)
        self.assertLess(out.index("right, wording allowed"), out.index("right, word for word"))
        saved = json.loads((self.root / "evidence" / "set-C.json").read_text())
        self.assertEqual((saved["engine"], saved["total"]["right"], saved["total"]["wrong_real"]), (f"rules@{COMMIT}", 1, 1))
        for text in (out, json.dumps(saved), score.RUNS.read_text()):
            self.assertNotIn("SECRET", text)

    def test_one_run_per_set_and_commit(self):
        group = self.group([self.label()])
        self.go(group)
        with self.assertRaises(run_frozen.RepeatRun):
            self.go(group)
        self.go(group, tag="rules@" + "b" * 40)

    def test_scoring_that_stopped_is_done_again_without_the_engine(self):
        group = self.group([self.label()])
        with patch.object(sets, "summary", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.go(group)

        def never(*_, **__):
            raise AssertionError("the engine ran twice")
        self.assertIn("did not run a second time", self.go(group, never))
        with self.assertRaises(run_frozen.RepeatRun):
            self.go(group)

    def test_readings_changed_by_hand_are_not_scored(self):
        group = self.group([self.label()])
        with patch.object(sets, "summary", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.go(group)
        path = self.root / "runs" / "set-C-readings.jsonl"
        path.write_text(path.read_text().replace("3 over 4", "3 over 5"))
        with self.assertRaises(run_frozen.RepeatRun):
            self.go(group)

    def test_a_document_that_stops_the_engine_counts_as_missed(self):
        def engine(data, doc, **_):
            if doc == "two":
                raise RuntimeError("SECRET")
            return [self.reading(doc)]
        out = self.go(self.group([self.label(), self.label("two")]), engine)
        self.assertIn("the engine stopped on two (RuntimeError)", out)
        self.assertNotIn("SECRET", out)
        total = json.loads((self.root / "evidence" / "set-C.json").read_text())["total"]
        self.assertEqual((total["right"], total["missed"]), (1, 1))

    def test_a_formula_that_stops_the_engine_is_named_in_a_note(self):
        def engine(data, doc, **_):
            return [{**self.reading(doc), "status": "cant_tell", "speech": None, "problems": [f"low_confidence: {STOPPED} (KeyError)"]}]
        self.assertIn("the engine stopped on 1 formula(s) in one; they count as can't tell", self.go(self.group([self.label()]), engine))

    def test_a_missing_second_set_is_found_before_the_first_one_runs(self):
        good = self.group([self.label()])
        bad = sets.TestSet("B", "made up", self.root, good.docs, self.root / "nothing.jsonl")
        with self.assertRaisesRegex(ValueError, "no label file"):
            run_frozen.run_sets([good, bad], "rules@" + COMMIT, "rules", self.root / "runs", self.root / "evidence")
        self.assertNotIn("started", score.RUNS.read_text())

    def test_real_sets_need_the_flag_and_the_right_engine(self):
        with patch.object(sets, "load", side_effect=AssertionError("opened a frozen set")):
            code, _, err = call("--sets", "C", "--engine", "rules", "--engine-commit", COMMIT)
            self.assertEqual(code, 2)
            self.assertIn("--frozen", err)
            code, _, err = call("--frozen", "--sets", "C", "--engine", "rules", "--engine-commit", COMMIT)
            self.assertEqual(code, 2)
            self.assertIn("no commit", err)

    def test_other_engine_files_are_refused(self):
        first = sets.git("log", "--diff-filter=A", "--format=%H", "--", "engine/reader.py").splitlines()[-1]
        with self.assertRaisesRegex(ValueError, "Check out that commit"):
            sets.engine_commit(first)


if __name__ == "__main__":
    unittest.main()
