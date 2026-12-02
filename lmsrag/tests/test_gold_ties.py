import numpy as np

from lmsrag.retrieval import gold_ties as T
from lmsrag.retrieval.ltr import template_order


def test_rule_order_is_template_order():
    rng = np.random.default_rng(0)
    for _ in range(50):
        n = int(rng.integers(2, 12))
        scores = rng.choice([0.1, 0.2, 0.3], size=n)  # many ties
        ids = np.array([f"c{j:02d}" for j in rng.permutation(n)])
        tpl = rng.choice(["a", "b", "c", ""], size=n).astype(object)
        got = T.ordered(scores, ids, tpl, np.zeros(n))
        assert got.tolist() == template_order(scores, ids, tpl).tolist()


def test_best_and_worst_bracket_rule():
    scores = np.array([0.5, 0.5, 0.5, 0.2])
    ids = np.array(["a", "b", "c", "d"])
    labels = np.array([0, 2, 1, 2])
    keys = T.tie_keys(labels)
    best = T.ordered(scores, ids, None, keys["best"])
    worst = T.ordered(scores, ids, None, keys["worst"])
    rule = T.ordered(scores, ids, None, keys["rule"])
    assert ids[best].tolist() == ["b", "c", "a", "d"]
    assert ids[worst].tolist() == ["a", "c", "b", "d"]
    assert ids[rule].tolist() == ["a", "b", "c", "d"]


def test_template_order_with_tie_key_keeps_one_chunk_per_template_first():
    scores = np.array([0.9, 0.9, 0.9, 0.1])
    ids = np.array(["a1", "a2", "b1", "c1"])
    tpl = np.array(["A", "A", "B", "C"], dtype=object)
    labels = np.array([0, 2, 0, 1])
    best = T.ordered(scores, ids, tpl, T.tie_keys(labels)["best"])
    # the best chunk of template A (label 2) comes first; every template appears once before A's second chunk
    assert ids[best].tolist() == ["a2", "b1", "c1", "a1"]
