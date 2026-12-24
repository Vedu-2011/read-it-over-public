"""An error on one odd formula must not lose the rest of the file."""
import pytest

from engine import read
from engine.dev import fuzz
from engine.fix import fix
from engine.reader import STOPPED

from .pdfmaker import make_pdf
from .test_adversary import HF


pytestmark = pytest.mark.filterwarnings("ignore:the engine stopped on this math")     # everywhere else this warning fails the test


def _pdf() -> bytes:
    return make_pdf(b"BT /F1 12 Tf 72 700 Td (3 + 4 = 7) Tj 0 -100 Td (5 + 1 = 6) Tj ET", HF)


def _break(monkeypatch, where: str) -> None:
    """The formula that starts with 3 fails, the way "10^8 m/s" did for one commit."""
    if where == "tree":
        from engine.rules import RegionParser as owner
        name = "parse"
    else:
        from engine import reader as owner
        name = "check"
    real = getattr(owner, name)

    def failing(first, glyphs, *rest, **kw):
        page = first.pm.page if where == "tree" else first
        if any(page.glyphs[i].ch == "3" for i in glyphs):
            raise KeyError("v")
        return real(first, glyphs, *rest, **kw)
    monkeypatch.setattr(owner, name, failing)


@pytest.mark.parametrize("where", ["tree", "check"])
def test_the_rest_of_the_file_is_still_read(monkeypatch, where):
    _break(monkeypatch, where)
    pdf = _pdf()
    odd, fine = sorted(read(pdf), key=lambda r: r["status"])
    assert (odd["status"], odd["why"], odd["speech"]) == ("cant_tell", "low_confidence", None)
    assert STOPPED in odd["problems"][0] and "KeyError" in odd["problems"][0]
    assert (fine["status"], fine["speech"]) == ("ok", "five plus one equals six")
    fixed = fix(pdf, [odd, fine])
    assert fixed


@pytest.mark.parametrize("where", ["tree", "check"])
def test_the_random_page_run_still_calls_it_a_crash(monkeypatch, where):
    _break(monkeypatch, where)
    assert STOPPED in fuzz._run(_pdf(), "x")[2]


def test_it_warns_so_a_mistake_in_the_engine_is_seen(monkeypatch):
    _break(monkeypatch, "check")
    with pytest.warns(RuntimeWarning, match=STOPPED):
        read(_pdf())


def test_a_good_file_is_no_crash():
    assert fuzz._run(_pdf(), "x")[2] is None
