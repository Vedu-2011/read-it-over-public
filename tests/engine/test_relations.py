"""The trained relation model: pair labels from trees, the weights file, and parsing made-up pages."""
import numpy as np
import pytest

from engine.dev.synth import make_document
from engine.glyphs import read_pages
from engine.relations import (N_FEATURES, RELATIONS, ModelParser, RelationModel, WEIGHTS, default_model,
                              relations_from_tree)
from engine.rules import PageMath
from engine.tree import canonical


def g(t, v, ids):
    return {"t": t, "v": v, "g": ids}


def test_pairs_from_a_mixed_number_with_power():
    # 2 3/4 + x^2   glyphs: 2=0, 3=1, 4=2, +=3, x=4, 2=5 ; bar = line 7
    tree = {"t": "row", "c": [
        {"t": "mixed", "w": g("num", "2", [0]), "f": {"t": "frac", "n": g("num", "3", [1]),
                                                       "d": g("num", "4", [2]), "bar": [], "line": 7}},
        g("op", "+", [3]),
        {"t": "sup", "b": g("id", "x", [4]), "e": g("num", "2", [5])}]}
    rel = relations_from_tree(tree)
    G, L = (lambda i: ("g", i)), ("l", 7)
    assert rel[(L, G(1))] == "over" and rel[(L, G(2))] == "under"
    assert rel[(G(1), G(2))] == "under" and rel[(G(2), G(1))] == "over"
    assert rel[(G(4), G(5))] == "power"
    assert rel[(G(0), L)] == "next_to" and rel[(G(0), G(3))] == "next_to" and rel[(G(3), G(4))] == "next_to"
    assert (G(5), G(3)) not in rel           # exponent and the plus are not linked: "separate"
    assert (G(1), G(0)) not in rel           # numerator and whole number: "separate"


def test_root_pairs():
    tree = {"t": "root", "c": {"t": "row", "c": [g("num", "9", [1]), g("op", "+", [2]), g("id", "x", [3])]},
            "i": None, "g": [0]}
    rel = relations_from_tree(tree)
    assert all(rel[(("g", 0), ("g", k))] == "inside_root" for k in (1, 2, 3))
    assert rel[(("g", 1), ("g", 2))] == "next_to"


def test_weights_file_is_small_and_loads():
    assert WEIGHTS.exists() and WEIGHTS.stat().st_size < 200_000
    model = default_model()
    assert model.mean.shape == (N_FEATURES,)
    assert model.meta["seed"] == 20261222
    p = model.probs(np.zeros((3, N_FEATURES)))
    assert p.shape == (3, len(RELATIONS))
    assert np.allclose(p.sum(axis=1), 1.0)
    assert 0.0 <= model.expression_confidence(0.9, 5) <= 1.0


def test_expression_confidence_without_calibration_is_min_p():
    params = {"mean": [0.0] * N_FEATURES, "std": [1.0] * N_FEATURES,
              "layers": [[np.zeros((N_FEATURES, len(RELATIONS))).tolist(), [0.0] * len(RELATIONS)]]}
    assert RelationModel(params).expression_confidence(0.7, 3) == 0.7


@pytest.mark.parametrize("seed", [20001, 20002])
def test_model_reads_held_out_made_up_pages(seed):
    # made-up TEST pages (never trained or calibrated on); most trees must come back exactly
    pdf, exprs = make_document(seed)
    pm = PageMath(read_pages(pdf, [1])[0])
    right = sum(canonical(ModelParser(pm).parse(e["glyph_ids"], e["line_ids"]).tree) == canonical(e["tree"])
                for e in exprs)
    assert len(exprs) >= 8
    assert right >= 0.8 * len(exprs)


def test_made_up_pages_are_reproducible():
    a, ea = make_document(7)
    b, eb = make_document(7)
    assert [canonical(e["tree"]) for e in ea] == [canonical(e["tree"]) for e in eb]
