"""AMENDMENT-11: score the five stored AMENDMENT-10 probes and the released probe under both judges.

Judge 1 is the sealed judge (results/cohort-run-4 labels and features), judge 2 the second judge
(results/a9-judge2-1 labels and features). The unit is the union of cohort ids labeled by either judge, as in
AMENDMENT-9; a trace with no labeled chunk under one judge adds no chunk and no pair there.

python amend11_across_judges.py --out <json> [--boot 10000]
"""
import argparse
import json
import os

import numpy as np

import amend9_10_stats as st
import common
from src import probe

J1_RUN = os.path.join(common.PKG, "results", "cohort-run-4")
J2_RUN = os.path.join(common.PKG, "results", "a9-judge2-1")
PROBE_DIR = os.path.join(common.PKG, "results", "a10-retrain-1", "probes")
SEEDS = (0, 1, 2, 3, 4)
STREAMS = (0, 1, 2)
STATS = ("pooled_auc", "within_auc_pairs", "within_auc_traces", "pooled_minus_within")


def labeled_ids(run, cohort):
    return {int(r["id"]) for r in common.read_jsonl(os.path.join(run, "labels.jsonl")) if int(r["id"]) in cohort}


def score_rows(run, ids, weights):
    """Rows for st.Table: stored labels, probe scores recomputed from the stored features (empty rows for ids with
    no scored chunk). weights None keeps the stored released-probe scores."""
    stored = {int(r["id"]): r for r in common.read_jsonl(os.path.join(run, "scores.jsonl"))}
    rows = []
    for i in ids:
        r = stored.get(i)
        if r is None or not r["labels"]:
            rows.append({"id": i, "labels": [], "probe": [], "probe_question_only": np.nan})
            continue
        if weights is None:
            rows.append({"id": i, "labels": r["labels"], "probe": r["probe"], "probe_question_only": r["probe_question_only"]})
            continue
        z = np.load(os.path.join(run, "features", f"{i}.npz"))
        chunks = z["chunks"].astype(np.float32)
        if len(chunks) != len(r["labels"]):
            raise ValueError(f"{run} id {i}: {len(chunks)} feature rows, {len(r['labels'])} labels")
        rows.append({"id": i, "labels": r["labels"], "probe": probe.probe_probs(weights, chunks).tolist(),
                     "probe_question_only": float(probe.probe_probs(weights, z["question"].astype(np.float32)[None])[0])})
    return rows


def lower_bounds(boot, names, stat):
    return {k: boot[k][stat]["lo"] for k in names}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    cohort = set(common.cohort_ids())
    ids = sorted(labeled_ids(J1_RUN, cohort) | labeled_ids(J2_RUN, cohort))
    probes = {"released": None}
    for s in SEEDS:
        probes[f"seed{s}"] = probe.load_probe(os.path.join(PROBE_DIR, f"seed-{s}.safetensors"))
    tables = {}
    for name, w in probes.items():
        tables[f"{name}_j1"] = st.Table(score_rows(J1_RUN, ids, w))
        tables[f"{name}_j2"] = st.Table(score_rows(J2_RUN, ids, w))
    point = {k: t.point() for k, t in tables.items()}
    diffs = [(f"{p}_j2", f"{p}_j1") for p in probes]
    res = {"amendment": "AMENDMENT-11.md", "units": len(ids), "n_boot": a.boot, "streams": list(STREAMS),
           "inputs": {"judge1": os.path.relpath(J1_RUN, common.PKG), "judge2": os.path.relpath(J2_RUN, common.PKG),
                      "probes": os.path.relpath(PROBE_DIR, common.PKG)},
           "point": point, "bootstrap": {}}
    for s in STREAMS:
        res["bootstrap"][str(s)] = st.bootstrap(tables, a.boot, s, diff_pairs=diffs)
    b0 = res["bootstrap"]["0"]
    retrained = [f"seed{s}_{j}" for s in SEEDS for j in ("j1", "j2")]
    res["across_judges_range"] = {
        stat: {"retrained_min": float(min(point[k][stat] for k in retrained)),
               "retrained_max": float(max(point[k][stat] for k in retrained)),
               "retrained_lowest_lower_bound": float(min(b0[k][stat]["lo"] for k in retrained)),
               "retrained_highest_upper_bound": float(max(b0[k][stat]["hi"] for k in retrained)),
               "judge1_mean": float(np.mean([point[f"seed{s}_j1"][stat] for s in SEEDS])),
               "judge2_mean": float(np.mean([point[f"seed{s}_j2"][stat] for s in SEEDS])),
               "released_j1": float(point["released_j1"][stat]), "released_j2": float(point["released_j2"][stat])}
        for stat in STATS}
    reading = {}
    for stat in ("within_auc_pairs", "within_auc_traces"):
        lo1 = [b0[f"seed{s}_j1"][stat]["lo"] for s in SEEDS]
        lo2 = [b0[f"seed{s}_j2"][stat]["lo"] for s in SEEDS]
        if min(lo1 + lo2) > 0.5:
            verdict = "above 0.5 for every retrained probe under both judges"
        elif min(lo1) > 0.5 or min(lo2) > 0.5:
            verdict = "depends on the judge: every lower bound above 0.5 under one judge only"
        else:
            verdict = "not above 0.5 for every retrained probe under either judge"
        reading[stat] = {"verdict": verdict, "lower_bounds_judge1": lo1, "lower_bounds_judge2": lo2}
    lo_d = [b0[k]["pooled_minus_within"]["lo"] for k in retrained]
    reading["pooled_minus_within"] = {"all_ten_lower_bounds_above_0": bool(min(lo_d) > 0), "lower_bounds": lo_d}
    reading["judge_effect"] = {
        p: {stat: {"point": float(point[f"{p}_j2"][stat] - point[f"{p}_j1"][stat]),
                   "lo": b0[f"{p}_j2_minus_{p}_j1"][stat]["lo"], "hi": b0[f"{p}_j2_minus_{p}_j1"][stat]["hi"],
                   "excludes_0": bool(b0[f"{p}_j2_minus_{p}_j1"][stat]["lo"] > 0 or b0[f"{p}_j2_minus_{p}_j1"][stat]["hi"] < 0)}
            for stat in STATS}
        for p in probes}
    res["reading"] = reading
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["across_judges_range"], indent=1))


if __name__ == "__main__":
    main()
