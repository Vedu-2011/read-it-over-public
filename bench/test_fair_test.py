"""bench/fair_test.py on made-up labels, made-up PDFs and a fake client. Nothing here calls a service."""
import hashlib
import io
import json
import threading
import time
from types import SimpleNamespace

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, TextStringObject

from bench import fair_test as f
from bench.baselines import strip_alternates
from data.fetch import ROOT, source_path
from engine.dev import plain_ai

SECRET = "seventeen over ninety nine"


def label(doc, page, n, speech, kind="fraction", bbox=(0, 0, 10, 10)):
    return {"doc": doc, "page": page, "id": f"{doc}-{page}-{n}", "speech": speech, "kind": kind, "bbox": list(bbox)}


def reply(said=None, stop="end_turn", tokens=(1000, 100), text=None):
    body = json.dumps({"expressions": said}) if text is None else text
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=body)],
                           usage=SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1]))


class APIConnectionError(Exception):
    pass


class APITimeoutError(APIConnectionError):
    pass


class ConnectError(Exception):
    pass


def no_network():
    error = APIConnectionError()
    error.__cause__ = ConnectError()
    return error


class Refused(Exception):
    def __init__(self, status):
        super().__init__(SECRET)
        self.status_code = status


class Client:
    """Answers from a list of replies per message; the last one repeats."""

    def __init__(self, script=None, default=None):
        self.script, self.default, self.calls, self.lock = script or {}, default or reply(["x"]), [], threading.Lock()
        self.messages = self

    def create(self, **sent):
        name = sent["messages"][0]["content"][0]["text"]
        with self.lock:
            self.calls.append((name, sent))
            line = self.script.get(name)
            got = self.default if not line else line.pop(0) if len(line) > 1 else line[0]
        if isinstance(got, BaseException):
            raise got
        return got


def jobs(*names):
    return {n: (lambda n=n: [{"type": "text", "text": n}]) for n in names}


def run(client, folder, *names, cap=5.0):
    return f.ask(jobs(*names), folder, cap, client, sleep=lambda s: None)


# ------------------------------------------------------------------ the request and the rule are the practice ones

def test_request_rule_and_settings_are_plain_ai_s_own():
    assert f.match is plain_ai.match and f.REQUEST is plain_ai.REQUEST and f.SCHEMA is plain_ai.SCHEMA
    assert (f.MODEL, f.EFFORT, f.DPI) == (plain_ai.MODEL, plain_ai.EFFORT, plain_ai.DPI) == ("claude-opus-5-6", "medium", 110)


def test_the_call_is_the_practice_call(tmp_path):
    client = Client()
    run(client, tmp_path, "a")
    assert client.calls[0][1] == {
        "model": plain_ai.MODEL, "max_tokens": 16000,
        "output_config": {"effort": plain_ai.EFFORT, "format": {"type": "json_schema", "schema": plain_ai.SCHEMA}},
        "messages": [{"role": "user", "content": [{"type": "text", "text": "a"}]}]}


@pytest.mark.skipif(not source_path(ROOT, "ny2023g3").exists(), reason="practice PDF not downloaded")
@pytest.mark.parametrize("way", f.WAYS)
def test_content_is_the_practice_content(way):
    lock = threading.Lock()
    pdf = source_path(ROOT, "ny2023g3").read_bytes()
    assert f.content(pdf, 5, way, lock) == plain_ai.content("ny2023g3", 5, way, lock)


def test_alt_and_actual_text_never_reach_the_message():
    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"/Span <</ActualText (" + SECRET.encode() + b")>> BDC BT /F1 12 Tf 20 100 Td (17 99) Tj ET EMC")
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer._root_object[NameObject("/StructTreeRoot")] = writer._add_object(
        DictionaryObject({NameObject("/Alt"): TextStringObject(SECRET)}))
    out = io.BytesIO()
    writer.write(out)
    assert SECRET.encode() in out.getvalue()
    clean = strip_alternates(out.getvalue())
    assert SECRET.encode() not in clean
    sent = f.content(clean, 1, "text", threading.Lock())[0]["text"]
    assert SECRET not in sent and "17 99" in sent


# ------------------------------------------------------------------ ask

def test_each_answer_is_saved_and_nothing_is_asked_twice(tmp_path):
    first = Client({"b": [no_network()]})
    result = run(first, tmp_path, "a", "b")
    assert (result["answered"], result["left to ask"]) == (1, 1)
    second = Client()
    result = run(second, tmp_path, "a", "b")
    assert [name for name, _ in second.calls] == ["b"]
    assert (result["answered"], result["left to ask"], result["dollars"]) == (2, 0, 0.01)
    assert run(third := Client(), tmp_path, "a", "b")["answered"] == 2 and not third.calls


def test_answers_land_on_disk_before_the_run_ends(tmp_path):
    class Slow(Client):
        def create(self, **sent):
            time.sleep(0.01)
            return super().create(**sent)
    client = Slow({"b": [KeyboardInterrupt()]})
    f.WORKERS, kept = 1, f.WORKERS
    try:
        with pytest.raises(KeyboardInterrupt):
            run(client, tmp_path, "a", "b", *[str(n) for n in range(30)])
    finally:
        f.WORKERS = kept
    assert len(client.calls) < 32
    assert f.Answers(tmp_path).said["a"] == ["x"]


@pytest.mark.parametrize("bad", [reply(stop="max_tokens"), reply(stop="refusal"), reply(stop="schema_enforcement_failed"),
                                 reply(text="not json"), reply(text='{"expressions": [1]}')])
def test_three_unusable_replies_count_as_nothing_found(tmp_path, bad):
    client = Client({"a": [bad]})
    result = run(client, tmp_path, "a")
    assert len(client.calls) == 3 and result["gave up after 3 replies"] == 1 and result["left to ask"] == 0
    assert result["dollars"] == round(3 * f.dollars([1000, 100]), 2)
    assert run(again := Client(), tmp_path, "a")["left to ask"] == 0 and not again.calls


def test_a_busy_service_is_tried_three_times_and_left_for_later(tmp_path):
    client = Client({"a": [Refused(529)]})
    result = run(client, tmp_path, "a")
    assert len(client.calls) == 3 and result["left to ask"] == 1 and result["gave up after 3 replies"] == 0


@pytest.mark.parametrize("status", [401, 403, 404])
def test_a_refused_key_or_request_stops_the_whole_run(tmp_path, status):
    client = Client(default=Refused(status))
    result = run(client, tmp_path, *[str(n) for n in range(40)])
    assert len(client.calls) <= f.WORKERS and result["stopped by"] == f"error {status}" and result["left to ask"] == 40


def test_one_page_the_service_refuses_does_not_stop_the_others(tmp_path):
    client = Client({"7": [Refused(400)]})
    result = run(client, tmp_path, *[str(n) for n in range(40)])
    assert result["answered"] == 39 and result["left to ask"] == 1 and result["stopped by"] is None
    assert [name for name, _ in client.calls].count("7") == 1


def test_an_empty_account_stops_the_run_and_blames_no_page(tmp_path):
    client = Client(default=Refused(400))
    result = run(client, tmp_path, *[str(n) for n in range(40)])
    assert len(client.calls) <= f.REFUSED_IN_A_ROW + f.WORKERS
    assert result["stopped by"] == "error 400" and result["left to ask"] == 40 and result["dollars"] == 0


def test_the_cap_is_never_passed_even_if_every_reply_is_as_long_as_it_can_be(tmp_path):
    client = Client(default=reply(["x"], tokens=(12000, f.MAX_TOKENS)))
    result = run(client, tmp_path, *[str(n) for n in range(40)], cap=2.0)
    assert result["dollars"] <= 2.0 and result["stopped by"] == "cap" and result["left to ask"] > 0
    assert len(client.calls) == int(2.0 // f.WORST)
    assert not run(more := Client(), tmp_path, *[str(n) for n in range(40)], cap=2.0)["answered"] > len(client.calls)
    assert not more.calls


def test_a_timeout_is_counted_as_money_spent(tmp_path):
    result = run(Client({"a": [APITimeoutError(), reply(["x"])]}), tmp_path, "a")
    assert result["answered"] == 1 and result["dollars"] == round(f.WORST + f.dollars([1000, 100]), 2)
    assert f.Answers(tmp_path).spent == pytest.approx(f.WORST + f.dollars([1000, 100]))


def test_lost_and_killed_calls_count_as_money_but_unsent_ones_do_not(tmp_path):
    assert run(Client({"a": [APIConnectionError()]}), tmp_path / "1", "a")["dollars"] == round(3 * f.WORST, 2)
    assert run(Client({"a": [no_network()]}), tmp_path / "2", "a")["dollars"] == 0
    f.Answers(f.outside_git(tmp_path / "3")).add("a", "sent")                 # killed before the reply
    assert f.Answers(tmp_path / "3").spent == f.WORST
    assert run(Client(), tmp_path / "3", "a")["dollars"] == round(f.WORST + f.dollars([1000, 100]), 2)


def test_a_half_written_line_is_asked_again(tmp_path):
    run(Client(), tmp_path, "a", "b")
    path = tmp_path / "answers.jsonl"
    path.write_text(path.read_text()[:-20])
    client = Client()
    assert run(client, tmp_path, "a", "b")["answered"] == 2 and len(client.calls) == 1


def test_another_request_cannot_share_the_folder(tmp_path):
    run(Client(), tmp_path, "a")
    about = json.loads((tmp_path / "setup.json").read_text())
    (tmp_path / "setup.json").write_text(json.dumps({**about, "effort": "high"}))
    with pytest.raises(SystemExit):
        run(Client(), tmp_path, "a")


def test_answers_cannot_be_saved_inside_the_repo():
    with pytest.raises(SystemExit):
        f.outside_git(f.REPO / "docs" / "nope")
    assert not (f.REPO / "docs" / "nope").exists()


def test_ask_prints_no_words_from_answers_or_errors(tmp_path, capsys):
    result = run(Client({"a": [reply([SECRET])], "b": [Refused(400)]}), tmp_path, "a", "b")
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err + json.dumps(result)


# ------------------------------------------------------------------ score

LABELS = [label("d1", 1, 1, "three over four"), label("d1", 1, 2, "x to the power of two", "exponent"),
          label("d1", 2, 1, "three over four"), label("d2", 1, 1, "one over two"), label("d2", 1, 2, "one over two")]


def test_a_reading_only_counts_on_its_own_page_and_once():
    said = {("d1", 1): ["three over four", "x squared"], ("d1", 2): ["one over two"], ("d2", 1): ["one over two"]}
    assert f.hits(LABELS, lambda d, p: said[d, p]) == [True, True, False, True, False]


def test_app_row_uses_only_what_it_said_and_counts_cant_tell_on_labelled_pages():
    readings = [{"doc": "d1", "page": 1, "speech": "three over four", "status": "ok"},
                {"doc": "d1", "page": 1, "speech": "x squared", "status": "cant_tell"},
                {"doc": "d9", "page": 1, "speech": None, "status": "cant_tell"}]
    got = f.app_row(LABELS, readings)
    assert all(found == [True, False, False, False, False] for found in got["found"].values()) and got["cant_tell"] == 1


def test_the_two_rules_differ_only_in_the_wording_list_and_treat_every_row_alike():
    labels = [label("d", 1, 1, "negative two over three"),
              label("d", 1, 2, "three times open parenthesis x close parenthesis")]
    said = ["minus two over three", "three open parenthesis x close parenthesis"]
    assert f.both(labels, lambda d, p: said) == {"the practice rule": [False, False],
                                                 "the final test's own wording list": [True, True], f.LATER: [True, True]}
    swapped = [label("d", 1, n, s) for n, s in enumerate(said)]
    assert all(f.hits(swapped, lambda d, p: [lb["speech"] for lb in labels], f.loose))
    assert not any(f.hits(labels, lambda d, p: ["plus two over three", "three x"], f.loose))


def test_claude_row_reads_its_own_way_and_a_failed_page_finds_nothing(tmp_path):
    run(Client({"S/d1/1/text": [reply(["three over four", "Can't tell"])], "S/d1/1/picture": [reply(stop="refusal")]}),
        tmp_path, "S/d1/1/text", "S/d1/1/picture")
    answers = f.Answers(tmp_path)
    text, picture = (f.claude_row(LABELS, "S", way, answers) for way in f.WAYS)
    assert sum(text["found"]["the practice rule"]) == 1 and text["cant_tell"] == 1
    assert sum(picture["found"]["the practice rule"]) == 0 and picture["cant_tell"] == 0


def test_ranges_redraw_whole_documents():
    app = [True] * 3 + [False] * 2
    r = f.ranges(LABELS, app, app)
    assert r["share"] == (0.0, 1.0) and r["gap"] == (0.0, 0.0)
    assert f.ranges(LABELS, [False] * 5, app)["gap"] == (0.0, 1.0)


def test_table_leaves_a_marked_empty_place_for_claude():
    rows = {name: f.row({rule: [True] * 5 for rule in f.RULES}, 0) for name in (f.APP, f.FINDER_OFF, f.STORED)}
    lines = f.table("Set S", LABELS, rows)
    assert sum("NOT RUN YET" in line for line in lines) == 4
    assert not any(lb["speech"] in line for lb in LABELS for line in lines)


def test_changed_saved_answers_are_refused(tmp_path):
    (tmp_path / f.RUN).mkdir(parents=True)
    (tmp_path / f.RUN / "set-A-readings.jsonl").write_text("{}\n")
    with pytest.raises(SystemExit):
        f.saved_readings(tmp_path, "A")


def test_write_changes_only_the_marked_part(tmp_path):
    page = tmp_path / "R.md"
    page.write_text(f"before\n{f.START}\nold\n{f.END}\nafter\n")
    f.write(["new"], page)
    assert page.read_text() == f"before\n{f.START}\n\nnew\n{f.END}\nafter\n"


def test_estimate_uses_the_practice_prices():
    assert 1.5 < f.estimate(104) < 3


# ------------------------------------------------------------------ causes

def test_the_picture_of_a_miss_has_its_box_on_the_math():
    """Boxes count up from the bottom of the page, and a page need not start at 0, 0."""
    import pypdfium2
    paper = PdfWriter()
    page = paper.add_blank_page(300, 400)
    page.mediabox.lower_left, page.mediabox.upper_right = (-10, -20), (290, 380)
    ink = DecodedStreamObject()
    ink.set_data(b"0 g 100 300 40 10 re f")                    # one black block near the top
    page[NameObject("/Contents")] = paper._add_object(ink)
    out = io.BytesIO()
    paper.write(out)
    picture = f.drawn(pypdfium2.PdfDocument(out.getvalue())[0], [100, 300, 140, 310], [])
    dots = [(x, y) for x in range(picture.width) for y in range(picture.height)]
    black = [at for at in dots if max(picture.getpixel(at)) < 60]
    red = [at for at in dots if picture.getpixel(at) == (255, 0, 0)]
    assert black and red
    for side in (0, 1):
        assert min(r[side] for r in red) < min(b[side] for b in black)
        assert max(b[side] for b in black) < max(r[side] for r in red)
        assert (max(r[side] for r in red) - min(r[side] for r in red)) < (max(b[side] for b in black) - min(b[side] for b in black)) + 20


def test_causes_must_cover_every_piece_and_add_up(tmp_path):
    pieces = ((1, "A"), (2, "C"), (3, "C"))
    (tmp_path / "sample.jsonl").write_text("".join(json.dumps({"n": n, "set": s}) + "\n" for n, s in pieces))
    (tmp_path / "causes.json").write_text(json.dumps({"1": "p", "2": "q"}))
    with pytest.raises(SystemExit):
        f.causes(tmp_path)
    (tmp_path / "causes.json").write_text(json.dumps({"1": "p", "2": "q", "3": "p"}))
    (tmp_path / "second.json").write_text(json.dumps({"1": "p", "2": "p"}))
    lines = f.causes(tmp_path)
    assert "| p | 1 | 1 | 2 |" in lines and "| All | 1 | 2 | 3 |" in lines and "agreed on 1 of 2" in lines[-1]


def test_the_request_has_not_changed_since_practice():
    known = hashlib.sha256((plain_ai.REQUEST + json.dumps(plain_ai.SCHEMA, sort_keys=True)).encode()).hexdigest()
    assert known == "9bc4caed9c5e5d7f2b820e75bc083b8e2c9e16b8c0dbe6eab0dfce278a190332"


# ------------------------------------------------------------------ found after the run

def test_wordings_found_after_the_run_never_touch_the_two_scores():
    labels = [label("d", 1, 1, "88 q minus pi"), label("d", 1, 2, "71 to the power of begin w plus 46 end"),
              label("d", 1, 3, "x to the power of 2 end power")]
    said = ["eighty eight q minus \u03c0", "seventy one to the power of w plus forty six end power", "x cubed"]
    found = f.both(labels, lambda d, p: said)
    assert [found[rule] for rule in f.RULES] == [[False] * 3] * 2
    assert found[f.LATER] == [True, True, False]


def test_the_last_table_shows_both_numbers_for_every_row():
    rows = {f.APP: f.row({**{rule: [True, False] for rule in f.RULES}, f.LATER: [True, True]}, 0)}
    lines = f.later_table({"A": (2, rows)})
    assert f"| {f.APP} | 2 (1) |" in lines and f"| {f.PICTURE} | **NOT RUN YET** |" in lines
