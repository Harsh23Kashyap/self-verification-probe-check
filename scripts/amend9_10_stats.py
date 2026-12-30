"""Point values and problem-cluster bootstrap intervals for AMENDMENT-9 and AMENDMENT-10.

Within-trace AUC of a resample is computed from per-trace (wins, pairs) sums: copies of a trace never pair, so the
pair-weighted value is sum(wins) / sum(pairs) over the picked traces and the trace-weighted value is the mean of
wins / pairs over picked traces with both classes. Point values are checked against src/metrics.py.
"""
import numpy as np

import common  # noqa: F401
from src import metrics


class Table:
    def __init__(self, rows, score_key="probe"):
        self.ids = [int(r["id"]) for r in rows]
        self.scores = [np.asarray(r[score_key], float) for r in rows]
        self.labels = [np.asarray(r["labels"], bool) for r in rows]
        self.q = [float(r["probe_question_only"]) if "probe_question_only" in r else np.nan for r in rows]
        self.wins = np.zeros(len(rows))
        self.pairs = np.zeros(len(rows))
        for j, (s, y) in enumerate(zip(self.scores, self.labels)):
            self.wins[j], self.pairs[j] = metrics._pair_counts(s[y], s[~y])

    def flat(self, pick):
        s = np.concatenate([self.scores[j] for j in pick])
        y = np.concatenate([self.labels[j] for j in pick])
        return s, y

    def stats(self, pick):
        s, y = self.flat(pick)
        w, n = self.wins[pick], self.pairs[pick]
        pooled = metrics.auc(s, y)
        within_p = w.sum() / n.sum() if n.sum() else np.nan
        within_t = float(np.mean(w[n > 0] / n[n > 0])) if (n > 0).any() else np.nan
        return {"pooled_auc": pooled, "within_auc_pairs": within_p, "within_auc_traces": within_t,
                "pooled_minus_within": pooled - within_p}

    def point(self):
        pick = np.arange(len(self.ids))
        out = self.stats(pick)
        s, y = self.flat(pick)
        g = np.concatenate([[i] * len(lab) for i, lab in zip(self.ids, self.labels)])
        assert abs(out["within_auc_pairs"] - metrics.within_auc(s, y, g, "pairs")) < 1e-12
        assert abs(out["within_auc_traces"] - metrics.within_auc(s, y, g, "groups")) < 1e-12
        within, total, mixed = metrics.pair_split(y, g)
        out.update({"n_traces": len(self.ids), "n_chunks": int(len(y)), "positive_rate": float(y.mean()),
                    "traces_with_both_classes": mixed, "within_pairs": within, "all_pairs": total,
                    "chunks_per_trace": float(len(y) / len(self.ids))})
        if not np.isnan(self.q).all():
            qs = np.concatenate([[q] * len(lab) for q, lab in zip(self.q, self.labels)])
            out["question_only_pooled_auc"] = metrics.auc(qs, y)
        return out


def bootstrap(tables, n_boot=10000, seed=0, diff_pairs=()):
    """tables: dict name -> Table over the same trace ids in the same order. Returns per-table intervals for each
    statistic and, for (a, b) in diff_pairs, intervals of a minus b on the same resampled traces."""
    names = list(tables)
    n = len(tables[names[0]].ids)
    for k in names:
        assert tables[k].ids == tables[names[0]].ids, "tables must share trace ids and order"
    rng = np.random.default_rng(seed)
    draws = {k: {} for k in names}
    for _ in range(n_boot):
        pick = rng.integers(0, n, size=n)
        for k in names:
            for stat, v in tables[k].stats(pick).items():
                draws[k].setdefault(stat, []).append(v)
    out = {}
    for k in names:
        out[k] = {stat: _interval(v) for stat, v in draws[k].items()}
    for a, b in diff_pairs:
        out[f"{a}_minus_{b}"] = {stat: _interval(np.asarray(draws[a][stat]) - np.asarray(draws[b][stat])) for stat in draws[a]}
    return out


def _interval(v):
    v = np.asarray(v, float)
    f = v[np.isfinite(v)]
    return {"lo": float(np.percentile(f, 2.5)), "hi": float(np.percentile(f, 97.5)), "sd": float(np.std(f)), "n_finite": int(len(f))}
