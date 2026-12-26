"""Runs on the Colab machine, not on a Mac: asks both models every question, the untrained one first.

Beside it in /content/adaption: run_model.py (the same file the Mac used, so the server flags and settings are the same),
questions.json ([key, prompt] only, no labels) and adapter.gguf. It downloads llama.cpp build 12359 and the base model from their
public pages, checks both against their checksums, and stops if anything differs. Replies are saved one by one, so running it again
goes on where it was.
"""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

HOME = Path("/content/adaption")
RELEASE = "https://github.com/ggml-org/llama.cpp/releases/download/b12359/"
MODEL_URL = "https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf"
SHA = {
    "llama-b12359-bin-ubuntu-cuda-12.8-x64.tar.gz": "50c937bec5bbd9f74c99138034f7403283ee21f1943f2429d7b1e4c079eafc11",
    "cudart-llama-b12359-bin-ubuntu-cuda-12.8-x64.tar.gz": "75a12d227f44a391608992329241765343bd143ee9445b90dc62e154ee726e5d",
    "Qwen3.5-4B-Q4_K_M.gguf": "217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14",
    "adapter.gguf": "2b54d9b5bfa65fb6b83a45cd56d4683066fbb39ec4c8df58d614aeeb70c310bb",
}
QUESTIONS_MARK = "58edc7ed0fcb38d5b178385a088c9ecc35f5f2c7054e3f212e489ba65de1edfc"      # the questions the Mac run answered
BUILD = "build 12359, commit b1b770d90"


def checked(name: str, url: str | None = None) -> Path:
    path = HOME / name
    if url and not path.exists():
        print("downloading", name, flush=True)
        partial = path.with_name(name + ".partial")
        subprocess.run(["curl", "-sfL", "--retry", "5", "-o", partial, url], check=True)
        partial.rename(path)
    with path.open("rb") as stream:
        found = hashlib.file_digest(stream, "sha256").hexdigest()
    if found != SHA[name]:
        raise SystemExit(f"{name} is not the file it should be: {found}")
    return path


def install_server() -> None:
    folder = HOME / "llama"
    for name in [n for n in SHA if n.endswith(".tar.gz")]:
        archive = checked(name, RELEASE + name)
        with tarfile.open(archive) as tar:
            tar.extractall(folder, filter="data")
    binary = next(folder.rglob("llama-server"))
    libraries = sorted({str(p.parent) for p in folder.rglob("*.so*")})
    os.environ["PATH"] = f"{binary.parent}:{os.environ['PATH']}"
    os.environ["LD_LIBRARY_PATH"] = ":".join([*libraries, os.environ.get("LD_LIBRARY_PATH", "")])
    devices = subprocess.run(["llama-server", "--list-devices"], capture_output=True, text=True)
    print(devices.stdout, devices.stderr[-1500:], flush=True)
    if "CUDA0" not in devices.stdout + devices.stderr:
        raise SystemExit("llama-server does not see the graphics card")


def main() -> None:
    sys.path.insert(0, str(HOME))
    import run_model as M
    M.DATA = HOME
    questions = [{"key": key, "prompt": prompt} for key, prompt in json.loads((HOME / "questions.json").read_text(encoding="utf-8"))]
    if M.questions_mark(questions) != QUESTIONS_MARK:
        raise SystemExit("these are not the questions the Mac run answered")
    adapter = checked("adapter.gguf")
    install_server()
    model = checked("Qwen3.5-4B-Q4_K_M.gguf", MODEL_URL)
    if BUILD not in M.setup_for(model, None)["server"]:
        raise SystemExit(f"not {BUILD}: {M.setup_for(model, None)['server']}")
    M.run("untrained", model, None, questions)
    M.run("trained", model, adapter, questions)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
