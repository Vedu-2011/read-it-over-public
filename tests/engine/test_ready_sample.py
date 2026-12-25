"""The New York page's fixed PDF is shipped ready made. Making it again with the engine the site ships gives the same file."""
import subprocess
import sys
from pathlib import Path

PUBLIC = Path(__file__).resolve().parents[2] / "web" / "public"
BAKED = PUBLIC / "samples" / "baked"
AGAIN = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("bake", "../scripts/bake-sample.py")
bake = importlib.util.module_from_spec(spec); spec.loader.exec_module(bake)
text, fixed = bake.make()
open(sys.argv[1], "w", encoding="utf-8").write(text); open(sys.argv[2], "wb").write(fixed)
"""


def test_the_ready_fixed_pdf_is_the_one_a_fresh_run_makes(tmp_path):
    # its own process: the site's copy of the engine, not the one this test run already loaded
    subprocess.run([sys.executable, "-B", "-c", AGAIN, tmp_path / "again.json", tmp_path / "again.pdf"], cwd=PUBLIC, check=True)
    assert (tmp_path / "again.pdf").read_bytes() == (BAKED / "ny2023-grade3-page9-fixed.pdf").read_bytes()
    assert (tmp_path / "again.json").read_text("utf-8") == (BAKED / "ny2023-grade3-page9.json").read_text("utf-8")
