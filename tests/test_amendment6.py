import numpy as np

import amend6_analysis
import run_amendment6
from src import pad_layout


def test_released_batches_restart_per_file_and_take_batch_max():
    lengths = {0: [5, 9], 1: [3], 49: [7], 50: [2, 4]}
    out = pad_layout.released_batches(lengths, n_rows=100, file_size=50, batch_size=3)
    assert out[(0, 0)] == (5, 9, 0, 0) and out[(0, 1)] == (9, 9, 0, 0) and out[(1, 0)] == (3, 9, 0, 0)
    assert out[(49, 0)] == (7, 7, 0, 1)
    assert out[(50, 0)] == (2, 4, 1, 0) and out[(50, 1)] == (4, 4, 1, 0)


def test_released_batches_skip_traces_without_chunks():
    out = pad_layout.released_batches({0: [4], 2: [6]}, n_rows=3, file_size=3, batch_size=64)
    assert out == {(0, 0): (4, 6, 0, 0), (2, 0): (6, 6, 0, 0)}


def _t(scores, labels, groups):
    n = len(scores)
    return {"s": np.asarray(scores, float), "y": np.asarray(labels, bool), "g": np.asarray(groups),
            "q": np.zeros(n), "tm": np.zeros(n)}


def test_paired_difference_of_identical_arms_is_zero(monkeypatch):
    monkeypatch.setattr(amend6_analysis, "N_BOOT", 50)
    t = _t([0.9, 0.1, 0.6, 0.4, 0.7, 0.2], [1, 0, 1, 0, 0, 1], [0, 0, 1, 1, 2, 2])
    d = amend6_analysis.paired(t, dict(t))
    for v in d.values():
        assert v["point"] == 0 and all(c["lo"] == 0 and c["hi"] == 0 for c in v["ci"].values())


def test_paired_difference_sign():
    a = _t([0.1, 0.9, 0.2, 0.8], [1, 0, 1, 0], [0, 0, 1, 1])
    b = _t([0.9, 0.1, 0.8, 0.2], [1, 0, 1, 0], [0, 0, 1, 1])
    amend6_analysis.N_BOOT = 20
    d = amend6_analysis.paired(a, b)
    assert d["within_auc_pairs"]["point"] == 1.0
    amend6_analysis.N_BOOT = 10000


def test_runner_refuses_without_amendment6_seal(tmp_path, monkeypatch):
    monkeypatch.setattr(run_amendment6.A5, "seal_problems", lambda pkg: [])
    problems = run_amendment6.seal_problems(str(tmp_path))
    assert problems == ["no seal at results/freeze-amendment-6.json"]


def test_runner_refusals(tmp_path, monkeypatch):
    monkeypatch.setattr(run_amendment6, "seal_problems", lambda pkg: [])
    run_dir = tmp_path / "results" / "pad-arm-1"
    assert run_amendment6.preflight(str(tmp_path), str(run_dir), "mixed") == []
    assert "rest" not in " ".join(run_amendment6.preflight(str(tmp_path), str(run_dir), "mixed"))
    assert any("has not exited 0" in p for p in run_amendment6.preflight(str(tmp_path), str(run_dir), "rest"))
    (run_dir / "receipts").mkdir(parents=True)
    assert any("exists" in p for p in run_amendment6.preflight(str(tmp_path), str(run_dir), "mixed"))
    assert run_amendment6.preflight(str(tmp_path), str(run_dir), "mixed", resume=True) == []
    (run_dir / "receipts" / "extract-mixed.json.gz").write_bytes(b"")
    assert any("receipts already present" in p for p in run_amendment6.preflight(str(tmp_path), str(run_dir), "mixed", resume=True))
