"""Gets the trained adapter and the questions ready for Google Colab. No model runs here.

    python -m bench.adaption.trained_row

Unpacks ~/Hackathons/_data/forge/adaption/best-checkpoint.tgz into a new folder and turns the adapter into the format
llama.cpp reads. Writes colab-send/questions.json: names and prompts, no labels. Both models are then asked on Colab (colab_run.py).
Its run/untrained and run/trained come back as run/colab-untrained and run/colab-trained, which report.py reads.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tarfile
from contextlib import contextmanager
from pathlib import Path

from bench.adaption.run_model import DATA, all_questions, sha256

ARCHIVE = DATA / "best-checkpoint.tgz"
BASE_FILES = DATA / "qwen3.5-4b-config"
CONVERTER = DATA / "llama.cpp-b12359" / "convert_lora_to_gguf.py"
CONVERT_PYTHON = DATA / "convert-venv" / "bin" / "python"
ZSTANDARD = b"\x28\xb5\x2f\xfd"                             # the first four bytes of such a file
CONFIG, WEIGHTS = "adapter_config.json", ("adapter_model.safetensors", "adapter_model.bin")


@contextmanager
def opened(archive: Path):
    """The tar inside a .tgz, whether it is gzip (what the name says) or Zstandard (what Adaption sends)."""
    with archive.open("rb") as stream:
        zstandard = stream.read(4) == ZSTANDARD
    if not zstandard:
        with tarfile.open(archive, "r:*") as tar:
            yield tar
        return
    if not shutil.which("zstd"):
        raise SystemExit("this archive is Zstandard and the zstd command is not installed (brew install zstd)")
    with subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as tar:
            yield tar
        process.stdout.read()                               # the padding after the last file, so zstd can finish
    if process.returncode:
        raise SystemExit(f"{archive} is damaged: zstd stopped with {process.returncode}")


def unpack(archive: Path, into: Path) -> None:
    """The archive came from outside: plain files only, nothing written outside its own new folder."""
    partial = into.with_name(into.name + "-partial")
    if partial.exists():
        raise SystemExit(f"{partial} is left from a stopped unpack; move it away and run this again")
    with opened(archive) as tar:
        partial.mkdir(parents=True)
        tar.extractall(partial, filter="data")
    partial.rename(into)


def adapter_folder(unpacked: Path) -> Path:
    found = [p.parent for p in sorted(unpacked.rglob(CONFIG)) if any((p.parent / name).exists() for name in WEIGHTS)]
    if len(found) == 1:
        return found[0]
    if found:
        raise SystemExit("more than one adapter in the archive: " + ", ".join(str(p.relative_to(unpacked)) for p in found))
    names = [str(p.relative_to(unpacked)) for p in sorted(unpacked.rglob("*")) if p.is_file()][:20]
    raise SystemExit(f"no LoRA adapter ({CONFIG} beside its weights) in the archive. It holds: {', '.join(names)}. "
                     "A whole merged model needs convert_hf_to_gguf.py instead; this command does not do that.")


def check_config(folder: Path, same_base: bool = False) -> str:
    """Stops on an adapter that would load but measure the wrong thing. Gives the model it says it was trained on."""
    config = json.loads((folder / CONFIG).read_text(encoding="utf-8"))
    odd = [k for k in ("use_rslora", "alpha_pattern", "use_dora") if config.get(k)]
    if odd:
        raise SystemExit(f"the adapter uses {', '.join(odd)}; llama.cpp's converter ignores that and would run it at the wrong strength")
    name = str(config.get("base_model_name_or_path") or "not named")
    last = name.lower().rstrip("/").rsplit("/", 1)[-1]
    if not same_base and ("qwen3.5-4b" not in last or "base" in last):
        raise SystemExit(f"the adapter says it was trained on \"{name}\", and the untrained row is Qwen/Qwen3.5-4B. If the Adaption run "
                         "page says it is that same model, run this again with --same-base. If not, the two rows can't be compared.")
    return name


def convert(folder: Path, out: Path) -> None:
    partial = out.with_name(out.name + ".partial")
    done = subprocess.run([CONVERT_PYTHON, CONVERTER, "--base", BASE_FILES, "--outfile", partial, folder],
                          capture_output=True, text=True)
    if done.returncode or not partial.exists():
        raise SystemExit(f"the adapter could not be converted:\n{done.stderr[-2000:]}")
    partial.rename(out)


def prepare(archive: Path, same_base: bool = False) -> Path:
    if not archive.exists():
        raise SystemExit(f"{archive} is not here yet")
    mark = sha256(archive)
    home = DATA / "trained-adapter" / mark[:12]             # another archive gets another folder
    unpacked, ready = home / "unpacked", home / "adapter.gguf"
    if not unpacked.exists():
        unpack(archive, unpacked)
    folder = adapter_folder(unpacked)
    base = check_config(folder, same_base)
    if not ready.exists():
        convert(folder, ready)
    print(f"archive sha256 {mark}\nadapter trained on {base}\nadapter for llama.cpp: {ready}", flush=True)
    return ready


def write_questions() -> None:
    path = DATA / "colab-send" / "questions.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps([[q["key"], q["prompt"]] for q in all_questions()], ensure_ascii=False), encoding="utf-8")
    print(f"questions, no labels: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--same-base", action="store_true", help="the adapter's base is Qwen/Qwen3.5-4B though its config names it otherwise")
    args = parser.parse_args()
    prepare(args.archive.expanduser(), args.same_base)
    write_questions()


if __name__ == "__main__":
    main()
