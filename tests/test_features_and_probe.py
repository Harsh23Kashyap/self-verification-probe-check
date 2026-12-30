import numpy as np

from src import features, probe


def test_plan_positions_prefix_and_separate():
    lists = [[1, 2], [1, 2, 3, 4], [1, 9]]
    longest, pos, sep = features.plan_positions(lists)
    assert longest == 1 and pos == {0: 1, 1: 3} and sep == [2]


def test_prefix_texts_format():
    t = features.prefix_texts("Q?", ["c1", "c2"])
    assert t[1].endswith("<think>\nc1\n\nc2\n\n")
    assert t[0].count("<｜begin▁of▁sentence｜>") == 2


def test_mlp_probe_matches_manual():
    rng = np.random.default_rng(0)
    w = {"hidden.weight": rng.normal(size=(3, 4)).astype(np.float32), "hidden.bias": np.zeros(3, np.float32),
         "output.weight": rng.normal(size=(1, 3)).astype(np.float32), "output.bias": np.zeros(1, np.float32)}
    x = rng.normal(size=(2, 4)).astype(np.float32)
    manual = np.maximum(x @ w["hidden.weight"].T, 0) @ w["output.weight"].T
    assert np.allclose(probe.probe_logits(w, x), manual[:, 0])
