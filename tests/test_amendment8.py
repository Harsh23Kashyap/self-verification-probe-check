import os
import sys

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PKG)
sys.path.insert(0, os.path.join(PKG, "scripts"))
import amend8_early_exit as A8  # noqa: E402
import run_amendment8  # noqa: E402


def rows():
    return [
        {"id": 0, "labels": [False, True, True], "probe": [0.2, 0.9, 0.95], "token_lengths": [100, 200, 400], "probe_question_only": 0.7},
        {"id": 1, "labels": [True, True], "probe": [0.9, 0.6], "token_lengths": [50, 150], "probe_question_only": 0.9},
        {"id": 2, "labels": [False, False, False, False], "probe": [0.1, 0.3, 0.86, 0.2], "token_lengths": [10, 20, 30, 40], "probe_question_only": 0.2},
        {"id": 3, "labels": [True, False], "probe": [0.85, 0.4], "token_lengths": [30, 60], "probe_question_only": 0.9},
    ]


def brute(tr, w, t):
    """Loop version of the matched comparison for one weight vector w (copies per trace)."""
    stops = [next((k for k, p in enumerate(ps) if p > t), len(ps) - 1) for ps in tr.probe]
    acc = sum(wi * y[s] for wi, y, s in zip(w, tr.labels, stops)) / sum(w)
    sav = 1 - sum(wi * L[s] for wi, L, s in zip(w, tr.lengths, stops)) / sum(wi * L[-1] for wi, L in zip(w, tr.lengths))
    out = {}
    for name, z in (("question_only", tr.q), ("trace_mean", tr.mean)):
        pts = []
        for thr in [np.inf] + sorted(set(z), reverse=True):
            st = [0 if zi >= thr else len(y) - 1 for zi, y in zip(z, tr.labels)]
            a = sum(wi * y[s] for wi, y, s in zip(w, tr.labels, st)) / sum(w)
            sv = 1 - sum(wi * L[s] for wi, L, s in zip(w, tr.lengths, st)) / sum(wi * L[-1] for wi, L in zip(w, tr.lengths))
            pts.append((sv, a))
        xs, ys = zip(*pts)
        out[name] = acc - np.interp(sav, xs, ys)
    pts = []
    for m in range(tr.max_n, 0, -1):
        st = [min(m, len(y)) - 1 for y in tr.labels]
        a = sum(wi * y[s] for wi, y, s in zip(w, tr.labels, st)) / sum(w)
        sv = 1 - sum(wi * L[s] for wi, L, s in zip(w, tr.lengths, st)) / sum(wi * L[-1] for wi, L in zip(w, tr.lengths))
        pts.append((sv, a))
    xs, ys = zip(*pts)
    out["static"] = acc - np.interp(sav, xs, ys)
    return acc, sav, out


def test_probe_rule_uses_strictly_greater_and_runs_to_end():
    tr = A8.Traces(rows())
    assert list(tr.probe_stops(0.85)) == [1, 0, 2, 1]
    assert list(tr.probe_stops(0.99)) == [2, 1, 3, 1]


def test_vectorized_matches_loop_on_resamples():
    tr = A8.Traces(rows())
    C = np.array([[1, 1, 1, 1], [2, 0, 1, 1], [0, 3, 0, 1], [1, 0, 0, 3]], float)
    m = A8.matched(C, tr, 0.85)
    for b, w in enumerate(C):
        acc, sav, diffs = brute(tr, w, 0.85)
        assert abs(m["probe_accuracy"][b] - acc) < 1e-12 and abs(m["probe_saving"][b] - sav) < 1e-12
        for name, d in diffs.items():
            assert abs(m[f"probe_minus_{name}"][b] - d) < 1e-12, (b, name)


def test_tied_trace_scores_switch_together():
    tr = A8.Traces(rows())
    S, A = A8.blind_path(np.ones((1, 4)), tr, tr.q)
    assert S.shape == (1, 4)  # three distinct question scores (0.9 twice) plus the no-exit start
    assert np.all(np.diff(S[0]) >= 0)


def test_accuracy_differences_only_from_mixed_traces():
    r = rows()
    for row in r:
        if any(row["labels"]) and not all(row["labels"]):
            row["labels"] = [True] * len(row["labels"])
    tr = A8.Traces(r)
    m = A8.matched(np.ones((1, 4)), tr, 0.85)
    for name in A8.BLIND:
        assert abs(m[f"probe_minus_{name}"][0]) < 1e-12


def test_reading_rules():
    assert A8.reading({"lo": 0.01, "hi": 0.05}, "x")["side"].startswith("probe rule more accurate")
    assert A8.reading({"lo": -0.05, "hi": -0.01}, "x")["side"].startswith("x rule more accurate")
    r = A8.reading({"lo": -0.015, "hi": 0.019}, "x")
    assert "not shown to differ" in r["side"] and r["equivalent_within_margin"]
    assert not A8.reading({"lo": -0.03, "hi": 0.01}, "x")["equivalent_within_margin"]


def test_bad_lengths_rejected():
    r = rows()
    r[0]["token_lengths"] = [100, 100, 400]
    try:
        A8.Traces(r)
    except ValueError:
        return
    raise AssertionError("non-increasing token lengths accepted")


def test_runner_refuses_without_seal_and_existing_dir(tmp_path):
    (tmp_path / "results").mkdir()
    run_dir = tmp_path / "results" / "a8"
    run_dir.mkdir()
    problems = run_amendment8.preflight(str(tmp_path), str(run_dir))
    assert "no seal at results/freeze-amendment-8.json" in problems
    assert any("refusing to overwrite" in p for p in problems)
    assert sum("missing input" in p for p in problems) == 2
