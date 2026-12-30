"""AMENDMENT-8: early-exit replay from stored probe scores against rules that cannot rank chunks inside a trace.

  python amend8_early_exit.py --out <json> [--scores <scores.jsonl>] [--pad <scores.jsonl>] [--n-boot 10000] [--all-ids]

Rules (paper section 5.1): the probe rule stops a trace at the first chunk whose probe score exceeds a threshold and
takes that chunk's intermediate answer; with no such chunk it runs to the last labeled chunk. The static rule stops
after m chunks (min(m, n)). The question-only and trace-mean rules are the probe rule fed a score that is the same for
every chunk of a trace (the probe read at the end of the question, or the trace's mean probe score), so they stop at
the first chunk or run to the end. Accuracy is the share of traces whose stopping chunk is labeled correct; token
saving is 1 - (sum of prompt tokens at the stopping chunk) / (sum at the last labeled chunk), over traces.

Matched comparison: in each resample the saving S* of the probe rule at the threshold is computed, and each blind
family's accuracy at S* is read off its knob path by linear interpolation between adjacent knob settings (a rule that
randomizes between the two settings reaches that point). Problem-cluster percentile bootstrap, resampling streams
0, 1 and 2; copies of a trace are weighted by their count.
"""
import argparse
import json
import os

import numpy as np

import common

THRESHOLDS = (0.8, 0.85, 0.9)
PRIMARY_T = 0.85
STREAMS = (0, 1, 2)
STREAM_AGREEMENT = 0.01
EQUIVALENCE_MARGIN = 0.02
CURVE_T = tuple(round(float(x), 2) for x in np.arange(0.05, 0.951, 0.05)) + (0.98,)
CURVE_M = tuple(range(1, 21))
BLIND = ("question_only", "static", "trace_mean")


class Traces:
    def __init__(self, rows):
        rows = sorted(rows, key=lambda r: int(r["id"]))
        self.ids = [int(r["id"]) for r in rows]
        self.labels = [np.asarray(r["labels"], bool) for r in rows]
        self.probe = [np.asarray(r["probe"], float) for r in rows]
        self.lengths = [np.asarray(r["token_lengths"], float) for r in rows]
        for i, y, p, L in zip(self.ids, self.labels, self.probe, self.lengths):
            if not (len(y) == len(p) == len(L) and len(y) > 0):
                raise ValueError(f"trace {i}: labels, probe and token_lengths differ in length or are empty")
            if np.any(np.diff(L) <= 0):
                raise ValueError(f"trace {i}: token_lengths are not strictly increasing")
        self.n = np.array([len(y) for y in self.labels])
        self.N = len(self.ids)
        self.q = np.array([float(r["probe_question_only"]) for r in rows])
        self.mean = np.array([float(p.mean()) for p in self.probe])
        self.y_first = np.array([y[0] for y in self.labels], float)
        self.y_last = np.array([y[-1] for y in self.labels], float)
        self.cost_first = np.array([L[0] for L in self.lengths])
        self.full = np.array([L[-1] for L in self.lengths])
        self.mixed = np.array([y.any() and not y.all() for y in self.labels])
        self.max_n = int(self.n.max())
        m = np.arange(1, self.max_n + 1)
        self.static_y = np.array([[y[min(k, len(y)) - 1] for k in m] for y in self.labels], float)
        self.static_cost = np.array([[L[min(k, len(L)) - 1] for k in m] for L in self.lengths])

    def probe_stops(self, t):
        out = []
        for p in self.probe:
            over = np.nonzero(p > t)[0]
            out.append(int(over[0]) if len(over) else len(p) - 1)
        return np.array(out)

    def outcome(self, stops):
        y = np.array([lab[s] for lab, s in zip(self.labels, stops)], float)
        cost = np.array([L[s] for L, s in zip(self.lengths, stops)])
        return y, cost


def acc_saving(C, y, cost, full):
    """C: (B, N) resample counts. Returns accuracy and token saving per resample."""
    n = C.sum(axis=1)
    return C @ y / n, 1.0 - (C @ cost) / (C @ full)


def blind_path(C, tr, z):
    """Knob path of the first-over-threshold rule fed a per-trace score z (constant inside a trace). As the threshold
    falls, traces switch from running to the end to stopping at the first chunk, in descending z; tied z switch
    together. Returns (savings, accuracies), each (B, groups + 1), savings non-decreasing along axis 1."""
    values = np.unique(z)[::-1]
    G = (z[:, None] == values[None, :]).astype(float)
    n = C.sum(axis=1)
    full = C @ tr.full
    dS = (C * (tr.full - tr.cost_first)) @ G / full[:, None]
    dA = (C * (tr.y_first - tr.y_last)) @ G / n[:, None]
    base = C @ tr.y_last / n
    S = np.concatenate([np.zeros((len(C), 1)), np.cumsum(dS, axis=1)], axis=1)
    A = np.concatenate([base[:, None], base[:, None] + np.cumsum(dA, axis=1)], axis=1)
    return S, A


def static_path(C, tr):
    n = C.sum(axis=1)
    full = C @ tr.full
    S = 1.0 - (C @ tr.static_cost) / full[:, None]
    A = (C @ tr.static_y) / n[:, None]
    return S[:, ::-1], A[:, ::-1]  # m from max_n down to 1, so savings rise


def interp_rows(target, S, A):
    return np.array([np.interp(t, s, a) for t, s, a in zip(target, S, A)])


def matched(C, tr, t):
    """Accuracy and saving of the probe rule at threshold t, and each blind family's accuracy at the same saving."""
    y, cost = tr.outcome(tr.probe_stops(t))
    acc, sav = acc_saving(C, y, cost, tr.full)
    out = {"probe_accuracy": acc, "probe_saving": sav}
    paths = {"question_only": blind_path(C, tr, tr.q), "static": static_path(C, tr), "trace_mean": blind_path(C, tr, tr.mean)}
    for name, (S, A) in paths.items():
        out[f"{name}_accuracy_at_matched_saving"] = interp_rows(sav, S, A)
        out[f"probe_minus_{name}"] = acc - out[f"{name}_accuracy_at_matched_saving"]
    no_exit = C @ tr.y_last / C.sum(axis=1)
    out["no_exit_accuracy"] = no_exit
    out["probe_minus_no_exit"] = acc - no_exit
    for k, v in out.items():
        if not np.all(np.isfinite(v)):
            raise FloatingPointError(f"non-finite values in {k}")
    return out


def counts_matrix(N, n_boot, seed):
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, N, size=(n_boot, N))
    C = np.zeros((n_boot, N))
    for b in range(n_boot):
        C[b] = np.bincount(picks[b], minlength=N)
    return C


def interval(v):
    v = np.asarray(v, float)
    return {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "sd": float(np.std(v))}


def reading(iv, name):
    lo, hi = iv["lo"], iv["hi"]
    if lo > 0:
        side = f"probe rule more accurate than the {name} rule at the same token saving"
    elif hi < 0:
        side = f"{name} rule more accurate than the probe rule at the same token saving"
    else:
        side = f"probe rule not shown to differ from the {name} rule at the same token saving"
    equivalent = -EQUIVALENCE_MARGIN < lo and hi < EQUIVALENCE_MARGIN
    return {"side": side, "equivalent_within_margin": bool(equivalent), "margin": EQUIVALENCE_MARGIN}


def descriptive(tr, t):
    stops = tr.probe_stops(t)
    early = stops < tr.n - 1
    y, _ = tr.outcome(stops)
    em = early & tr.mixed
    return {"traces_stopped_before_last_chunk": int(early.sum()),
            "of_them_mixed": int(em.sum()),
            "mixed_early_correct_at_stop": int(y[em].sum()),
            "mixed_early_correct_at_last_chunk": int(tr.y_last[em].sum())}


def curves(tr):
    one = np.ones((1, tr.N))
    probe = []
    for t in CURVE_T:
        y, cost = tr.outcome(tr.probe_stops(t))
        a, s = acc_saving(one, y, cost, tr.full)
        probe.append({"threshold": t, "accuracy": float(a[0]), "saving": float(s[0])})
    S, A = static_path(one, tr)
    static = [{"m": m, "accuracy": float(A[0][tr.max_n - m]), "saving": float(S[0][tr.max_n - m])}
              for m in CURVE_M if m <= tr.max_n]
    return {"probe": probe, "static": static}


def analyze(rows, n_boot=10000, streams=STREAMS):
    # numpy 2.2 matmul on the macOS Accelerate BLAS raises spurious divide and overflow flags on finite inputs;
    # the flags are silenced here and every output is checked for finiteness in matched().
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        return _analyze(rows, n_boot, streams)


def _analyze(rows, n_boot, streams):
    tr = Traces(rows)
    for y, mixed in zip(tr.labels, tr.mixed):
        assert mixed or y.all() or not y.any()
    one = np.ones((1, tr.N))
    out = {"n_traces": tr.N, "n_chunks": int(tr.n.sum()), "mixed_traces": int(tr.mixed.sum()),
           "max_chunks": tr.max_n, "thresholds": {}, "n_boot": n_boot, "streams": list(streams),
           "note": "Accuracy differences between rules come only from mixed traces: in a trace whose chunks are all "
                   "right or all wrong, every stopping chunk has the same label. This follows from the definitions."}
    draws = {s: counts_matrix(tr.N, n_boot, s) for s in streams}
    for t in THRESHOLDS:
        point = {k: float(v[0]) for k, v in matched(one, tr, t).items()}
        res = {"point": point, "intervals": {}, "descriptive": descriptive(tr, t)}
        for s in streams:
            m = matched(draws[s], tr, t)
            res["intervals"][str(s)] = {k: interval(v) for k, v in m.items()}
        bounds_ok = {}
        for k in point:
            lo = [res["intervals"][str(s)][k]["lo"] for s in streams]
            hi = [res["intervals"][str(s)][k]["hi"] for s in streams]
            bounds_ok[k] = bool(max(lo) - min(lo) <= STREAM_AGREEMENT and max(hi) - min(hi) <= STREAM_AGREEMENT)
        res["streams_agree_within_0.01"] = bounds_ok
        rep = res["intervals"][str(streams[0])]
        res["reading"] = {name: reading(rep[f"probe_minus_{name}"], name.replace("_", " ")) for name in BLIND}
        out["thresholds"][str(t)] = res
    out["curves"] = curves(tr)
    p = out["thresholds"][str(PRIMARY_T)]
    out["endpoints"] = {
        "E8-1": {"what": "probe rule at 0.85 minus question-only rule, accuracy at matched token saving (primary)",
                 "point": p["point"]["probe_minus_question_only"],
                 "interval": p["intervals"][str(streams[0])]["probe_minus_question_only"],
                 "reading": p["reading"]["question_only"]},
        "E8-2": {"what": "probe rule at 0.85 minus static rule (fixed chunk count), accuracy at matched token saving",
                 "point": p["point"]["probe_minus_static"],
                 "interval": p["intervals"][str(streams[0])]["probe_minus_static"],
                 "reading": p["reading"]["static"]},
        "E8-3": {"what": "probe rule at 0.85 minus trace-mean rule (uses later chunks, not a usable rule), accuracy at matched token saving",
                 "point": p["point"]["probe_minus_trace_mean"],
                 "interval": p["intervals"][str(streams[0])]["probe_minus_trace_mean"],
                 "reading": p["reading"]["trace_mean"]},
    }
    return out


def load(path, all_ids=False):
    rows = common.read_jsonl(path)
    if not all_ids:
        cohort = set(common.cohort_ids())
        rows = [r for r in rows if int(r["id"]) in cohort]
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--scores", default=os.path.join(common.PKG, "results", "cohort-run-4", "scores.jsonl"))
    ap.add_argument("--pad", default=os.path.join(common.PKG, "results", "pad-arm-1", "scores.jsonl"))
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--all-ids", action="store_true", help="development use: every row of the scores file")
    a = ap.parse_args(argv)
    cur = load(a.scores, a.all_ids)
    result = {"amendment": "AMENDMENT-8.md", "inputs": {"last_real_token": os.path.relpath(a.scores, common.PKG)},
              "last_real_token": analyze(cur, a.n_boot)}
    if a.pad and os.path.exists(a.pad):
        pad = load(a.pad, a.all_ids)
        if sorted(int(r["id"]) for r in pad) != sorted(int(r["id"]) for r in cur):
            raise SystemExit("pad layout and last-real-token layout cover different traces")
        lab = {int(r["id"]): r["labels"] for r in cur}
        if any(lab[int(r["id"])] != r["labels"] for r in pad):
            raise SystemExit("pad layout labels differ from the last-real-token labels")
        result["inputs"]["padded"] = os.path.relpath(a.pad, common.PKG)
        result["padded"] = analyze(pad, a.n_boot)
    with open(a.out, "x") as f:
        json.dump(result, f, indent=1)
    e = result["last_real_token"]["endpoints"]
    print(json.dumps({k: {"point": round(v["point"], 4), "lo": round(v["interval"]["lo"], 4),
                          "hi": round(v["interval"]["hi"], 4)} for k, v in e.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
