"""python -m pytest bench/adaption -q     (needs the practice PDFs for two tests; no model and no network)"""
import io
import json
import shutil
import subprocess
import tarfile

import pytest

from bench.adaption import pieces as P
from bench.adaption import report as R
from bench.adaption import run_model as M
from bench.adaption import trained_row as T
from bench.adaption.marks import ASK
from engine.glyphs import read_pages


@pytest.fixture(scope="module")
def dev5():
    if not P.SETS["dev5"][2].is_dir():
        pytest.skip("practice PDFs are not on this machine")
    return P.load_pieces("dev5")


def test_right_uses_the_whole_reply_and_the_project_rule():
    assert P.right("3/4 + 1", "three fourths plus one")
    assert not P.right("The answer is three fourths plus one", "three fourths plus one")
    assert not P.right("", "one") and not P.right(None, "one")
    assert not P.right("minus two", "negative two") and P.right("minus two", "negative two", wide=True)


def test_every_label_becomes_one_piece(dev5):
    assert len(dev5) == len({p["key"] for p in dev5}) == 149
    assert sum(p["prompt"] is None for p in dev5) == 30
    assert {p["app_did"] for p in dev5} <= {"missed", "can't tell", "answered"}


def test_the_rules_get_the_marks_that_are_in_the_prompt(dev5):
    folder = P.SETS["dev5"][2]
    for label in P.load_labels("dev5")[:40]:
        page = read_pages((folder / f"{label['doc']}.pdf").read_bytes(), [label["page"]])[0]
        letters, bars = P.marks_inside(page, label["bbox"])
        prompt = P.from_page(page, label["bbox"])
        lines = prompt[len(ASK):].split("\n") if prompt else []
        assert len(letters) == sum(not line.startswith("BAR ") for line in lines)
        assert not letters or len(bars) == sum(line.startswith("BAR ") for line in lines)


def test_the_apps_guess_also_covers_pieces_the_app_already_reads(dev5):
    assert sum(P.right(p["guess"], p["label"]) for p in dev5 if P.right(p["app"], p["label"])) > 40


def test_a_label_of_another_document_is_refused(tmp_path, monkeypatch):
    fake = tmp_path / "labels.jsonl"
    fake.write_text(json.dumps({"doc": "not-a-practice-file", "split": "dev5", "page": 1, "id": "p1-e1", "bbox": [0, 0, 1, 1],
                                "speech": "one", "kind": "other"}) + "\n")
    monkeypatch.setitem(P.SETS, "dev5", ("DEV-5", fake, *P.SETS["dev5"][2:]))
    with pytest.raises(SystemExit):
        P.load_labels("dev5")


def test_replies_survive_a_cut_line_and_never_mix_setups(tmp_path):
    (tmp_path / "answers.jsonl").write_text('{"key": "a", "said": "one"}\n{"key": "b", "sa')
    assert list(M.saved(tmp_path)) == ["a"]
    M.check_setup(tmp_path, {"model": "x"})
    M.check_setup(tmp_path, {"model": "x"})
    with pytest.raises(SystemExit):
        M.check_setup(tmp_path, {"model": "y"})


def piece(doc, app, did, **said):
    return {"key": f"{doc}{app}{did}", "set": "DEV-3", "doc": doc, "label": "one", "prompt": "p", "app": app, "app_did": did, "shown": None, "rules": None, "guess": None, **said}


@pytest.mark.parametrize("reading, words", [
    (None, None), ({"speech": None}, None), ({"speech": " x plus one "}, "x plus one"), ({"speech": "x \ue001 one"}, None), ({"speech": "x \ufffd"}, None)])
def test_the_shown_guess_follows_the_app(reading, words):
    assert P.shown_guess(reading) == words


def test_the_table_counts_each_group_and_leaves_the_trained_row_empty():
    rows = [piece("a", "one", "answered", untrained="two"), piece("a", None, "can't tell", untrained="one"),
            piece("b", None, "missed", untrained=None), piece("b", "two", "answered", untrained="1")]
    held = [{"label": "one", "hard": [], "untrained": "one"}, {"label": "one", "hard": ["gaps"], "untrained": "two"}]
    text = R.render(rows, held)
    main = next(line for line in text.splitlines() if line.startswith("| " + R.NOT_RIGHT))
    assert ", 3 pieces" in main and "2 of 3 = 67%" in main and main.endswith("|  |")
    assert "| Qwen 3.5 4B as it comes | 1 of 1 = 100%" in text       # it would break the one the app reads
    assert "Empty until the trained model has run." in text


def test_training_is_only_called_a_help_when_the_range_stays_above_zero():
    held = [{"label": "one", "hard": [], "untrained": "one", "trained": "one"}, {"label": "one", "hard": ["gaps"], "untrained": "one", "trained": "one"}]
    better = [piece(d, None, "can't tell", untrained="two", trained="one") for d in "abc"]
    mixed = [*better[:1], piece("d", None, "can't tell", untrained="one", trained="two"), piece("e", None, "missed", untrained="one", trained="one")]
    assert "so training helped here" in R.render(better, held)
    assert "I can't say training helped" in R.render(mixed, held)


def test_the_examples_follow_the_fixed_rule():
    unsure = [piece(str(i), None, "can't tell", trained=said) for i, said in enumerate(["two", None, "one", "a|b", "1", "one", "one", "3", "4"])]
    rows = [line for line in R.examples([piece("x", None, "missed", trained="one"), *unsure]) if line.startswith("| ")][1:]
    assert [line.split(" | ")[0] for line in rows] == [f"| {i}Nonecan't tell" for i in (2, 4, 5, 0, 3, 7)]
    assert "a\\|b" in rows[4]


def test_the_mac_run_is_only_compared():
    rows = [piece("a", None, "missed", mac="one", untrained="two"), piece("b", None, "missed", mac=None, untrained=None)]
    held = [{"label": "one", "hard": [], "mac": "one", "untrained": "one"}]
    text = R.render(rows, held)
    assert "for 1 of 2 real pieces and 1 of 1 made-up rows" in text
    assert next(line for line in text.splitlines() if line.startswith("| " + R.NOT_RIGHT)).count("0 of 2") == 3


def test_a_missing_reply_stops_the_report():
    with pytest.raises(SystemExit):
        R.with_answers([{"key": "a", "prompt": "p"}], "untrained", {})
    assert R.with_answers([{"key": "a", "prompt": None}], "untrained", {}) == [{"key": "a", "prompt": None, "untrained": None}]


def archive_of(path, files):
    with tarfile.open(path, "w:gz") as tar:
        for name, body in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return path


def test_the_adapter_is_found_wherever_the_archive_keeps_it(tmp_path):
    files = {"run/step-9/adapter_config.json": b'{"base_model_name_or_path": "Qwen/Qwen3.5-4B"}', "run/step-9/adapter_model.safetensors": b"x"}
    T.unpack(archive_of(tmp_path / "a.tgz", files), tmp_path / "out")
    folder = T.adapter_folder(tmp_path / "out")
    assert folder == tmp_path / "out" / "run" / "step-9"
    assert T.check_config(folder) == "Qwen/Qwen3.5-4B"


@pytest.mark.skipif(not shutil.which("zstd"), reason="zstd is not installed")
def test_a_zstandard_archive_unpacks_and_a_cut_one_stops(tmp_path):
    with tarfile.open(tmp_path / "a.tar", "w") as tar:
        info = tarfile.TarInfo("./adapter_config.json")
        info.size = 200_000
        tar.addfile(info, io.BytesIO(bytes(range(250)) * 800))
    subprocess.run(["zstd", "-q", tmp_path / "a.tar", "-o", tmp_path / "a.tgz"], check=True)
    T.unpack(tmp_path / "a.tgz", tmp_path / "out")
    assert (tmp_path / "out" / "adapter_config.json").read_bytes() == bytes(range(250)) * 800
    whole = (tmp_path / "a.tgz").read_bytes()
    (tmp_path / "cut.tgz").write_bytes(whole[:len(whole) // 2])
    with pytest.raises((SystemExit, tarfile.ReadError)):
        T.unpack(tmp_path / "cut.tgz", tmp_path / "cut")
    assert not (tmp_path / "cut").exists()


def test_a_file_that_points_outside_its_folder_is_refused(tmp_path):
    with pytest.raises(tarfile.FilterError):
        T.unpack(archive_of(tmp_path / "a.tgz", {"../../escaped.txt": b"x"}), tmp_path / "in" / "out")
    assert not (tmp_path / "escaped.txt").exists() and not (tmp_path / "in" / "out").exists()


@pytest.mark.parametrize("names, words", [
    (["model.safetensors", "config.json"], "no LoRA adapter"),
    (["a/adapter_config.json", "a/adapter_model.safetensors", "b/adapter_config.json", "b/adapter_model.safetensors"], "more than one")])
def test_an_archive_without_exactly_one_adapter_stops_with_a_reason(tmp_path, names, words):
    T.unpack(archive_of(tmp_path / "a.tgz", {n: b"{}" for n in names}), tmp_path / "out")
    with pytest.raises(SystemExit, match=words):
        T.adapter_folder(tmp_path / "out")


@pytest.mark.parametrize("config, words", [
    ({"base_model_name_or_path": "Qwen/Qwen3.5-4B-Base"}, "trained on"), ({}, "not named"),
    ({"base_model_name_or_path": "Qwen/Qwen3.5-4B", "use_rslora": True}, "wrong strength")])
def test_an_adapter_that_would_measure_the_wrong_thing_stops(tmp_path, config, words):
    (tmp_path / T.CONFIG).write_text(json.dumps(config))
    with pytest.raises(SystemExit, match=words):
        T.check_config(tmp_path)


def test_a_base_with_another_name_needs_someone_to_say_it_is_the_same(tmp_path):
    (tmp_path / T.CONFIG).write_text('{"base_model_name_or_path": "/data/weights"}')
    assert T.check_config(tmp_path, same_base=True) == "/data/weights"


def test_replies_count_only_for_the_questions_they_answered(tmp_path):
    asked = [{"key": "a", "prompt": "one"}]
    M.check_questions(tmp_path, asked)
    (tmp_path / "answers.jsonl").write_text(json.dumps({"key": "a", "said": "x\u2028y\u0085z"}, ensure_ascii=False) + "\n", encoding="utf-8")
    assert M.saved(tmp_path)["a"]["said"] == "x\u2028y\u0085z"
    M.check_questions(tmp_path, asked)
    with pytest.raises(SystemExit, match="other questions"):
        M.check_questions(tmp_path, [{"key": "a", "prompt": "two"}])


def test_the_trained_run_needs_the_untrained_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "DATA", tmp_path)
    with pytest.raises(SystemExit, match="untrained model first"):
        M.check_same_as_untrained({"server": "1", "adapter_sha256": "x"})
    (tmp_path / "run" / "untrained").mkdir(parents=True)
    (tmp_path / "run" / "untrained" / "setup.json").write_text('{"server": "1", "adapter_sha256": null}')
    M.check_same_as_untrained({"server": "1", "adapter_sha256": "x"})
    with pytest.raises(SystemExit, match="server"):
        M.check_same_as_untrained({"server": "2", "adapter_sha256": "x"})
