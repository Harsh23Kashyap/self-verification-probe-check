import os
import sys

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PKG)
sys.path.insert(0, os.path.join(PKG, "scripts"))
import amend12_question_probe as A12  # noqa: E402
import ruling1_diagnostics as R1  # noqa: E402
import run_amendment11_12 as RUN  # noqa: E402


def test_reading_sides_and_margin():
    assert A12.reading({"lo": 0.01, "hi": 0.015})["side"] == "chunk probe higher"
    assert A12.reading({"lo": 0.01, "hi": 0.015})["equivalent_within_margin"]
    assert A12.reading({"lo": 0.03, "hi": 0.05})["chunk_better_by_more_than_margin"]
    assert A12.reading({"lo": -0.03, "hi": 0.01})["side"] == "no detected difference"
    assert not A12.reading({"lo": -0.03, "hi": 0.01})["equivalent_within_margin"]
    assert A12.reading({"lo": -0.05, "hi": -0.01})["side"] == "question-only probe higher"


def test_linearised_equal_weights_matches_mean_formula():
    n = np.full(50, 4.0)
    a = np.linspace(0.2, 0.9, 50)
    out = R1.linearised(n, a)
    assert abs(out["pair_weighted_auc"] - a.mean()) < 1e-12
    assert abs(out["kish_effective_traces"] - 50) < 1e-9
    assert abs(out["linearised_halfwidth"] - 1.96 * np.sqrt(((a - a.mean()) ** 2).sum()) / 50) < 1e-12


def test_linearised_concentrated_pairs_shrink_effective_traces():
    n = np.array([1.0] * 49 + [400.0])
    assert R1.linearised(n, np.linspace(0, 1, 50))["kish_effective_traces"] < 2


def test_crosstab_counts():
    scored = [{"id": 0, "labels": [False, True]}, {"id": 1, "labels": [True, False]}, {"id": 2, "labels": [True]}]
    out = R1.crosstab(scored, {0: True, 1: True, 2: False})
    assert out["agree"] == 1 and out["disagree"] == 2
    assert out["cells"]["last_wrong__final_right"] == {"traces": 1, "mixed": 1}


def test_runner_refuses_existing_run_dir(tmp_path):
    problems = RUN.preflight(PKG, "a11", str(tmp_path))
    assert any("refusing to overwrite" in p for p in problems)
