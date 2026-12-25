"""One command that fills the trained row once the adapter file is here.

    python -m bench.adaption.trained_row

Unpacks ~/Hackathons/_data/forge/adaption/best-checkpoint.tgz into a new folder, turns the adapter into the format
llama.cpp reads, asks the trained model every question the untrained one got, and rewrites the numbers in
docs/evidence/ADAPTION.md. Run it again after a stop and it goes on where it was.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
from pathlib import Path

from bench.adaption.run_model import DATA, all_questions, run, sha256

ARCHIVE = DATA / "best-checkpoint.tgz"
MODEL = DATA / "models" / "Qwen3.5-4B-Q4_K_M.gguf"
BASE_FILES = DATA / "qwen3.5-4b-config"
CONVERTER = DATA / "llama.cpp-b12359" / "convert_lora_to_gguf.py"
CONVERT_PYTHON = DATA / "convert-venv" / "bin" / "python"
CONFIG, WEIGHTS = "adapter_config.json", ("adapter_model.safetensors", "adapter_model.bin")


def unpack(archive: Path, into: Path) -> None:
    """The archive came from outside: plain files only, nothing written outside its own new folder."""
    partial = into.with_name(into.name + "-partial")
    if partial.exists():
        raise SystemExit(f"{partial} is left from a stopped unpack; move it away and run this again")
    partial.mkdir(parents=True)
    with tarfile.open(archive, "r:*") as tar:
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


def base_named(folder: Path) -> str:
    """The model the adapter says it was trained on. The shapes are checked by llama-server when it loads."""
    name = str(json.loads((folder / CONFIG).read_text(encoding="utf-8")).get("base_model_name_or_path") or "not named")
    if "qwen3.5-4b" not in name.lower() or "base" in name.lower().rsplit("/", 1)[-1]:
        print(f"LOOK: the adapter says it was trained on {name}, and the untrained row is Qwen/Qwen3.5-4B. "
              "If those are different models the two rows can't be compared.", flush=True)
    return name


def convert(folder: Path, out: Path) -> None:
    partial = out.with_name(out.name + ".partial")
    done = subprocess.run([CONVERT_PYTHON, CONVERTER, "--base", BASE_FILES, "--outfile", partial, folder],
                          capture_output=True, text=True)
    if done.returncode or not partial.exists():
        raise SystemExit(f"the adapter could not be converted:\n{done.stderr[-2000:]}")
    partial.rename(out)


def prepare(archive: Path) -> Path:
    if not archive.exists():
        raise SystemExit(f"{archive} is not here yet")
    mark = sha256(archive)
    home = DATA / "trained-adapter" / mark[:12]             # another archive gets another folder
    unpacked, ready = home / "unpacked", home / "adapter.gguf"
    if not unpacked.exists():
        unpack(archive, unpacked)
    folder = adapter_folder(unpacked)
    base = base_named(folder)
    if not ready.exists():
        convert(folder, ready)
    print(f"archive sha256 {mark}\nadapter trained on {base}\nadapter for llama.cpp: {ready}", flush=True)
    return ready


def main() -> None:
    from bench.adaption.report import write
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--only-convert", action="store_true", help="stop before asking the model anything")
    args = parser.parse_args()
    ready = prepare(args.archive.expanduser())
    if args.only_convert:
        return
    run("trained", MODEL, ready, all_questions())
    write()


if __name__ == "__main__":
    main()
