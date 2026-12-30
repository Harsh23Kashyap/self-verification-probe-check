import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import amend9_10_stats as st  # noqa: E402
import amend10_train_eval as te  # noqa: E402
import judge_amend9_10 as ja  # noqa: E402
import run_amendment9_10 as ra  # noqa: E402
from src import metrics  # noqa: E402


def rows(seed=0, n=30):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        k = int(rng.integers(1, 7))
        out.append({"id": i, "labels": [bool(x) for x in rng.integers(0, 2, k)], "probe": rng.random(k).tolist(),
                    "probe_question_only": float(rng.random())})
    return out


def test_point_matches_metrics():
    t = st.Table(rows())
    p = t.point()
    s = np.concatenate(t.scores)
    y = np.concatenate(t.labels)
    assert abs(p["pooled_auc"] - metrics.auc(s, y)) < 1e-12


def test_fast_bootstrap_equals_metrics_bootstrap():
    t = st.Table(rows(1))
    s, y = np.concatenate(t.scores), np.concatenate(t.labels)
    g = np.concatenate([[i] * len(lab) for i, lab in zip(t.ids, t.labels)])
    _, lo, hi = metrics.cluster_bootstrap(lambda idx, cid: metrics.within_auc(s[idx], y[idx], cid, "pairs"), g, n_boot=200, seed=0)
    ours = st.bootstrap({"a": t}, 200, 0)["a"]["within_auc_pairs"]
    assert abs(ours["lo"] - lo) < 1e-12 and abs(ours["hi"] - hi) < 1e-12


def test_diff_of_identical_tables_is_zero():
    t = st.Table(rows(2))
    b = st.bootstrap({"a": t, "b": t}, 100, 0, diff_pairs=[("a", "b")])
    assert b["a_minus_b"]["pooled_auc"]["lo"] == 0 and b["a_minus_b"]["within_auc_traces"]["hi"] == 0


def test_judge_body_and_log(tmp_path):
    seen = {}

    def post(body, timeout):
        seen.update(body)
        return {"message": {"content": "{\"chunks\": []}"}, "prompt_eval_count": 10, "eval_count": 3, "done_reason": "stop"}

    chat = ja.make_raw_chat("gemma2:9b-instruct-q4_K_M", str(tmp_path / "calls.jsonl"), post=post)
    assert chat("hello", 50, 5) == "{\"chunks\": []}"
    assert seen["model"] == "gemma2:9b-instruct-q4_K_M" and seen["options"] == {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 50}
    line = json.loads((tmp_path / "calls.jsonl").read_text())
    assert line["prompt_eval_count"] == 10 and "hello" not in json.dumps(line)


def test_digest_refusal():
    assert ja.server_problems("gemma2:9b-instruct-q4_K_M", get=lambda p: {"models": [{"name": "gemma2:9b-instruct-q4_K_M", "digest": "x"}]})
    assert not ja.server_problems("gemma2:9b-instruct-q4_K_M", get=lambda p: {"models": [{"name": "gemma2:9b-instruct-q4_K_M", "digest": ja.DIGESTS["gemma2:9b-instruct-q4_K_M"]}]})


def test_phase_order(tmp_path):
    run = str(tmp_path / "r")
    assert ra.phase_problems(run, "label") == []
    assert ra.phase_problems(run, "score")
    os.makedirs(run)
    with open(os.path.join(run, "progress.jsonl"), "w") as f:
        f.write(json.dumps({"step": "label", "returncode": 1}) + "\n")
    assert ra.phase_problems(run, "label") == [] and ra.phase_problems(run, "score")
    with open(os.path.join(run, "progress.jsonl"), "a") as f:
        f.write(json.dumps({"step": "label", "returncode": 0}) + "\n")
    assert ra.phase_problems(run, "label") and ra.phase_problems(run, "score") == []
    assert ra.phase_problems(run, "analyze")


def test_train_one_learns_and_is_seeded():
    pytest.importorskip("torch")
    rng = np.random.default_rng(0)
    x = rng.normal(size=(400, 8)).astype(np.float32)
    y = (x[:, 0] > 0).astype(np.float32)
    w1, info = te.train_one(0, x[:300], y[:300], x[300:], y[300:])
    w2, _ = te.train_one(0, x[:300], y[:300], x[300:], y[300:])
    assert all(np.array_equal(w1[k], w2[k]) for k in w1)
    from src import probe
    assert metrics.auc(probe.probe_probs(w1, x[300:]), y[300:].astype(bool)) > 0.9
    assert set(w1) == {"hidden.weight", "hidden.bias", "output.weight", "output.bias"}
