import numpy as np
from sklearn.metrics import roc_auc_score

from src import metrics


def test_auc_matches_sklearn_with_ties():
    rng = np.random.default_rng(0)
    s = rng.integers(0, 5, 200).astype(float)
    y = rng.random(200) < 0.6
    assert abs(metrics.auc(s, y) - roc_auc_score(y, s)) < 1e-12


def test_constant_within_trace_score_gives_half():
    y = np.array([1, 0, 1, 1, 0, 0], bool)
    g = np.array([0, 0, 0, 1, 1, 1])
    s = np.array([0.9, 0.9, 0.9, 0.2, 0.2, 0.2])
    assert metrics.within_auc(s, y, g) == 0.5


def test_within_auc_ignores_cross_trace_pairs():
    y = np.array([1, 0, 1, 0], bool)
    g = np.array([0, 0, 1, 1])
    s = np.array([0.6, 0.5, 0.2, 0.1])
    assert metrics.within_auc(s, y, g) == 1.0
    assert metrics.auc(s, y) == 0.75


def test_pair_split_counts():
    y = np.array([1, 0, 1, 1, 1], bool)
    g = np.array([0, 0, 0, 1, 1])
    within, total, mixed = metrics.pair_split(y, g)
    assert (within, total, mixed) == (2, 4, 1)


def test_ece_and_brier():
    y = np.array([1, 0, 1, 0])
    p = np.array([0.9, 0.1, 0.9, 0.1])
    assert abs(metrics.brier(y, p) - 0.01) < 1e-12
    assert abs(metrics.ece(y, p) - 0.1) < 1e-12


def test_bootstrap_copies_do_not_pair():
    y = np.array([1, 0, 1, 0], bool)
    g = np.array([0, 0, 1, 1])
    s = np.array([0.9, 0.1, 0.8, 0.2])
    draws, lo, hi = metrics.cluster_bootstrap(lambda idx, cid: metrics.within_auc(s[idx], y[idx], cid), g, n_boot=200, seed=1)
    assert lo == hi == 1.0
