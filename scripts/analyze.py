"""Pooled and within-trace metrics with problem-cluster bootstrap intervals.

python analyze.py <scores.jsonl> <out.json> [--boot N] [--seeds 0 1 2]
"""
import argparse
import json
import os

import numpy as np

import common
from src import metrics


def table(rows):
    s, y, g, pos, rel, q = [], [], [], [], [], []
    for r in rows:
        k = len(r["labels"])
        s += r["probe"]
        y += r["labels"]
        g += [r["id"]] * k
        pos += list(range(k))
        rel += [(i + 1) / k for i in range(k)]
        q += [r["probe_question_only"]] * k
    tmean = []
    for r in rows:
        tmean += [float(np.mean(r["probe"]))] * len(r["labels"])
    return {k: np.asarray(v) for k, v in dict(s=s, y=y, g=g, pos=pos, rel=rel, q=q, tmean=tmean).items()}


def point(t):
    y, g = t["y"].astype(bool), t["g"]
    within, total, mixed = metrics.pair_split(y, g)
    return {
        "n_traces": int(len(np.unique(g))), "n_chunks": int(len(y)), "positive_rate": float(y.mean()),
        "traces_with_both_classes": mixed, "within_pairs": within, "all_pairs": total,
        "within_pair_fraction": within / total if total else float("nan"),
        "pooled_auc": metrics.auc(t["s"], y),
        "within_auc_pairs": metrics.within_auc(t["s"], y, g, "pairs"),
        "within_auc_traces": metrics.within_auc(t["s"], y, g, "groups"),
        "ece": metrics.ece(y, t["s"]), "brier": metrics.brier(y, t["s"]),
        "accuracy_at_0.5": float(((t["s"] > 0.5) == y).mean()),
        "question_only_probe_pooled_auc": metrics.auc(t["q"], y),
        "trace_mean_probe_pooled_auc": metrics.auc(t["tmean"], y),
        "position_within_auc_pairs": metrics.within_auc(t["pos"], y, g, "pairs"),
    }


def boot(t, n, seed):
    y = t["y"].astype(bool)

    def gap(idx, cid):
        return metrics.auc(t["s"][idx], y[idx]) - metrics.within_auc(t["s"][idx], y[idx], cid, "pairs")

    def within(idx, cid):
        return metrics.within_auc(t["s"][idx], y[idx], cid, "pairs")

    def pooled(idx, cid):
        return metrics.auc(t["s"][idx], y[idx])

    def vs_position(idx, cid):
        return metrics.within_auc(t["s"][idx], y[idx], cid, "pairs") - metrics.within_auc(t["pos"][idx], y[idx], cid, "pairs")

    out = {}
    for name, fn in dict(pooled_auc=pooled, within_auc_pairs=within, pooled_minus_within=gap, within_minus_position=vs_position).items():
        draws, lo, hi = metrics.cluster_bootstrap(fn, t["g"], n_boot=n, seed=seed)
        out[name] = {"lo": lo, "hi": hi, "sd": float(np.nanstd(draws))}
    return out


def label_audit(label_rows, keep):
    """Judge verdict against math-verify where both decide, label sources, failed windows, traces left unlabeled."""
    agree = both = failed = windows = unlabeled = 0
    sources = {}
    for r in label_rows:
        if keep is not None and r["id"] not in keep:
            continue
        failed += r.get("failed_windows", 0)
        windows += len(r.get("raw_replies", []))
        unlabeled += int(not r["labels"])
        for v, sym, src in zip(r["verdicts"], r["symbolic"], r["label_sources"]):
            sources[src] = sources.get(src, 0) + 1
            if v["result"] is not None and v["correctness"] is not None and sym is not None:
                both += 1
                agree += int(bool(v["correctness"]) == sym)
    return {"judge_vs_math_verify_agreement": agree / both if both else float("nan"), "chunks_both_decide": both,
            "label_sources": sources, "failed_windows": failed, "windows": windows, "traces_without_labeled_chunk": unlabeled}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scores")
    ap.add_argument("out")
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--subset", choices=["all", "cohort", "dev"], default="all")
    a = ap.parse_args()
    rows = common.read_jsonl(a.scores)
    keep = None
    if a.subset != "all":
        keep = set(common.cohort_ids() if a.subset == "cohort" else common.dev_ids())
        rows = [r for r in rows if r["id"] in keep]
    t = table(rows)
    lab_path = os.path.join(os.path.dirname(os.path.abspath(a.scores)), "labels.jsonl")
    audit = label_audit(common.read_jsonl(lab_path), keep if a.subset != "all" else None)
    res = {"subset": a.subset, "label_audit": audit, "point": point(t), "bootstrap": {str(s): boot(t, a.boot, s) for s in a.seeds}, "n_boot": a.boot}
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["point"], indent=1))


if __name__ == "__main__":
    main()
