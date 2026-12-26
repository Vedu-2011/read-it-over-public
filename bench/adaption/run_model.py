"""Ask one local model for the words of every real practice piece and every held-out made-up row.

    python -m bench.adaption.run_model untrained --model FILE.gguf
    python -m bench.adaption.run_model trained --model FILE.gguf --adapter ADAPTER.gguf

Starts its own llama-server on this Mac, asks one question at a time (temperature 0, thinking off, one try) and stops the
server. Replies go to ~/Hackathons/_data/forge/adaption/run/<reader>/, outside git. Run it again after a stop and it goes on
where it was; it refuses to mix replies from another model file, adapter or setting. Nothing leaves this computer.
On Google Colab, colab_run.py calls the same `run` with prompts only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import socket
import subprocess
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

DATA = Path.home() / "Hackathons" / "_data" / "forge" / "adaption"
READERS = ("untrained", "trained")
PORT = 8127
START_SECONDS = 180
ASK_SECONDS = 120
SETTINGS = {"temperature": 0, "seed": 20261225, "max_tokens": 256, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def held_out_rows() -> list[dict]:
    """The planner's 500 rows, only if they are byte for byte the ones the plan names."""
    path = DATA / "heldout.jsonl"
    wanted = dict(reversed(line.split()) for line in Path(__file__).with_name("DATA.sha256").read_text().splitlines())
    if sha256(path) != wanted["heldout.jsonl"]:
        raise SystemExit("heldout.jsonl is not the file in bench/adaption/DATA.sha256")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return [{"key": f"heldout/{i:03d}", "prompt": r["prompt"], "label": r["completion"], "hard": r["hard"]}
            for i, r in enumerate(rows)]


@contextmanager
def server(model: Path, adapter: Path | None, log: Path):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"port {PORT} is taken by another program; nothing was started")
    command = ["llama-server", "-m", str(model), "--host", "127.0.0.1", "--port", str(PORT), "-c", "4096", "-np", "1",
               "-ngl", "99", "--cache-ram", "0", "--offline"] + (["--lora", str(adapter)] if adapter else [])
    with log.open("ab") as stream:
        process = subprocess.Popen(command, stdout=stream, stderr=stream)
        try:
            wait_until_ready(process, log)
            yield
        finally:
            process.terminate()
            try:
                process.wait(20)
            except subprocess.TimeoutExpired:
                process.kill()


def wait_until_ready(process, log: Path) -> None:
    end = time.monotonic() + START_SECONDS
    while time.monotonic() < end:
        if process.poll() is not None:
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5):
                return
        except (urllib.error.URLError, OSError):            # still loading
            time.sleep(1)
    raise SystemExit(f"llama-server did not start; see {log}")


def ask(prompt: str) -> dict:
    body = json.dumps({"messages": [{"role": "user", "content": prompt}], **SETTINGS}).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", body,
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=ASK_SECONDS) as reply:
        choice = json.load(reply)["choices"][0]
    done = choice["finish_reason"] == "stop"                # cut off at the limit = no answer (PLAN.md)
    return {"said": (choice["message"].get("content") or "").strip() if done else None, "end": choice["finish_reason"]}


def saved(folder: Path) -> dict[str, dict]:
    path = folder / "answers.jsonl"
    if not path.exists():
        return {}
    text = path.read_bytes().decode("utf-8")
    if text and not text.endswith("\n"):                    # the run stopped in the middle of a line
        text = text[:text.rfind("\n") + 1]
        path.write_text(text, encoding="utf-8")
    return {row["key"]: row for row in map(json.loads, filter(None, text.split("\n")))}


def questions_mark(questions: list[dict]) -> str:
    """One checksum of every question's key and exact prompt."""
    return hashlib.sha256(json.dumps([[q["key"], q["prompt"]] for q in questions]).encode()).hexdigest()


def check_questions(folder: Path, questions: list[dict]) -> None:
    """Saved replies count only for the very questions they answered. A folder without replies gets the mark written."""
    path, mark = folder / "questions.sha256", questions_mark(questions)
    if not saved(folder) and not path.exists():
        path.write_text(mark + "\n")
    if not path.exists() or path.read_text().strip() != mark:
        raise SystemExit(f"{folder} holds replies to other questions than the code makes now (engine, labels or prompt changed); "
                         "move that folder away and run that model again")


def setup_for(model: Path, adapter: Path | None) -> dict:
    version = subprocess.run(["llama-server", "--version"], capture_output=True, text=True).stderr.splitlines()
    return {"model": model.name, "model_sha256": sha256(model), "adapter_sha256": sha256(adapter) if adapter else None,
            "server": next((line for line in version if "version" in line), "unknown"), "settings": SETTINGS}


def check_setup(folder: Path, setup: dict) -> None:
    path = folder / "setup.json"
    if path.exists() and json.loads(path.read_text()) != setup:
        raise SystemExit(f"{folder} holds replies from another model or setting; move that folder away first")
    path.write_text(json.dumps(setup, indent=1) + "\n")


def check_same_as_untrained(setup: dict) -> None:
    """PLAN.md: only the adapter may differ between the two models."""
    path = DATA / "run" / "untrained" / "setup.json"
    if not path.exists():
        raise SystemExit("run the untrained model first")
    other = json.loads(path.read_text())
    changed = [k for k in setup if k != "adapter_sha256" and setup[k] != other.get(k)]
    if changed:
        raise SystemExit(f"not the same as in the untrained run: {', '.join(changed)}. The untrained run had "
                         f"{ {k: other.get(k) for k in changed} }. Run both models again with the same setup.")


def run(reader: str, model: Path, adapter: Path | None, questions: list[dict]) -> Path:
    folder, setup = DATA / "run" / reader, setup_for(model, adapter)
    if adapter:
        check_same_as_untrained(setup)
    folder.mkdir(parents=True, exist_ok=True)
    check_setup(folder, setup)
    check_questions(folder, questions)
    have = saved(folder)
    left = [q for q in questions if q["prompt"] and q["key"] not in have]
    print(f"{reader}: {len(left)} to ask, {len(have)} already saved", flush=True)
    if left:
        with server(model, adapter, folder / "server.log"), (folder / "answers.jsonl").open("a", encoding="utf-8") as out:
            began = time.monotonic()
            for n, question in enumerate(left, 1):
                out.write(json.dumps({"key": question["key"], **ask(question["prompt"])}, ensure_ascii=False) + "\n")
                out.flush()
                if n % 100 == 0 or n == len(left):
                    print(f"{n}/{len(left)} in {time.monotonic() - began:.0f} s", flush=True)
    return folder


def all_questions() -> list[dict]:
    from bench.adaption.pieces import all_pieces
    return all_pieces() + held_out_rows()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", choices=READERS)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--adapter", type=Path)
    args = parser.parse_args()
    if (args.reader == "trained") != bool(args.adapter):
        raise SystemExit("the trained reader needs --adapter, and the untrained one must not have it")
    run(args.reader, args.model.expanduser(), args.adapter and args.adapter.expanduser(), all_questions())


if __name__ == "__main__":
    main()
