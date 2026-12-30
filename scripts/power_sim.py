"""Simulated 95% interval half-widths for the within-trace AUC and for pooled minus within-trace,
as a function of how many traces contain both a right and a wrong chunk.

Model: 488 traces, 8 chunks each (the paper's 4,089 chunks over 495 problems is 8.3). A trace is
all-right with probability a, all-wrong with probability b, otherwise mixed with each chunk right
with probability 0.6. Probe score = problem effect (sd 1.2, larger for all-right traces) plus a
chunk effect of size delta for right chunks plus noise. 300 bootstrap draws per replicate."""
import json
import sys

import numpy as np

sys.path.insert(0, ".")
from src import metrics


def one(rng, n_traces, p_mixed, delta):
    s, y, g = [], [], []
    for t in range(n_traces):
        u = rng.random()
        kind = "mixed" if u < p_mixed else ("right" if u < p_mixed + (1 - p_mixed) * 0.8 else "wrong")
        lab = rng.random(8) < 0.6 if kind == "mixed" else np.full(8, kind == "right")
        base = rng.normal(1.0 if kind == "right" else (-1.0 if kind == "wrong" else 0.0), 1.2)
        sc = base + delta * lab + rng.normal(0, 1, 8)
        s += list(sc); y += list(lab); g += [t] * 8
    s, y, g = np.array(s), np.array(y, bool), np.array(g)
    w = metrics.within_auc(s, y, g)
    _, lo, hi = metrics.cluster_bootstrap(lambda i, c: metrics.within_auc(s[i], y[i], c), g, n_boot=300, seed=int(rng.integers(1e9)))
    _, dlo, dhi = metrics.cluster_bootstrap(lambda i, c: metrics.auc(s[i], y[i]) - metrics.within_auc(s[i], y[i], c), g, n_boot=300, seed=int(rng.integers(1e9)))
    return w, (hi - lo) / 2, (dhi - dlo) / 2, metrics.pair_split(y, g)[2]


rng = np.random.default_rng(291)
out = []
for p_mixed in (0.08, 0.15, 0.3):
    for delta in (0.0, 0.5):
        reps = [one(rng, 488, p_mixed, delta) for _ in range(3)]
        out.append({"p_mixed": p_mixed, "delta": delta, "mixed_traces": float(np.mean([r[3] for r in reps])),
                    "within_auc": float(np.mean([r[0] for r in reps])), "within_halfwidth": float(np.mean([r[1] for r in reps])),
                    "gap_halfwidth": float(np.mean([r[2] for r in reps]))})
        print(json.dumps(out[-1]), flush=True)
