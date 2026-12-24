"""The worst-case pictures skip worksheets whose license forbids changed copies."""
from pathlib import Path

from bench.worksheets_cases import no_changes_allowed


def test_no_derivatives_sources_get_no_picture():
    assert no_changes_allowed("amsi-percent")          # CC BY-NC-ND 3.0


def test_open_and_public_domain_sources_keep_their_picture():
    for doc in ("umsmp-8ch7", "wallace-algebra", "orcca-p1", "sm35-4p50", "sis-em7"):
        assert not no_changes_allowed(doc), doc


def test_unknown_doc_is_not_blocked(tmp_path: Path):
    licenses = tmp_path / "w.csv"
    licenses.write_text("doc,publisher,title,grades,url,license,license_where\nx,p,t,3,u,CC BY-ND 4.0,here\n")
    assert no_changes_allowed("x", licenses)
    assert not no_changes_allowed("y", licenses)
