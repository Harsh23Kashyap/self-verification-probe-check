"""AMENDMENT-9 analysis: second-judge-family labels against the cohort-run-4 labels, with the frozen released probe.

python amend9_analysis.py --run <a9 run dir> --out <json>
"""
import argparse
import json
import os

import numpy as np

import amend9_10_stats as st
import common

BASE_RUN = os.path.join(common.PKG, "results", "cohort-run-4")


def rows_by_id(path, ids):
    rows = {int(r["id"]): r for r in common.read_jsonl(path)}
    empty = {"labels": [], "probe": [], "probe_question_only": np.nan}
    return [dict(rows.get(i, empty), id=i) for i in ids]


def answered(label_row):
    """Raw-chunk indices that reach a labeled result, with their labels (the merge points)."""
    from src import labeling

    out = {}
    for k, (v, src) in enumerate(zip(label_row["verdicts"], label_row["label_sources"])):
        lab, _ = labeling.final_label(v, label_row["answer"]) if v["result"] is not None else (None, "no_result")
        if lab is not None:
            out[k] = bool(lab)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    cohort = set(common.cohort_ids())
    lab2 = {int(r["id"]): r for r in common.read_jsonl(os.path.join(a.run, "labels.jsonl")) if int(r["id"]) in cohort}
    lab1 = {int(r["id"]): r for r in common.read_jsonl(os.path.join(BASE_RUN, "labels.jsonl")) if int(r["id"]) in cohort}
    ids = sorted(set(lab1) | set(lab2))
    t1 = st.Table(rows_by_id(os.path.join(BASE_RUN, "scores.jsonl"), ids))
    t2 = st.Table(rows_by_id(os.path.join(a.run, "scores.jsonl"), ids))

    def mixed(t):
        return {i for i, y in zip(t.ids, t.labels) if y.any() and (~y).any()}

    m1, m2 = mixed(t1), mixed(t2)
    agree = both = only1 = only2 = 0
    for i in ids:
        if i not in lab1 or i not in lab2:
            continue
        a1, a2 = answered(lab1[i]), answered(lab2[i])
        for k in set(a1) | set(a2):
            if k in a1 and k in a2:
                both += 1
                agree += int(a1[k] == a2[k])
            elif k in a1:
                only1 += 1
            else:
                only2 += 1
    failed = sum(r.get("failed_windows", 0) for r in lab2.values())
    windows = sum(len(r.get("raw_replies", [])) for r in lab2.values())
    res = {
        "cohort_traces": len(cohort), "labeled_by_both": len(set(lab1) & set(lab2)),
        "mixed": {"judge1": len(m1), "judge2": len(m2), "judge1_mixed_still_mixed": len(m1 & m2),
                  "judge2_only": len(m2 - m1), "judge1_only": len(m1 - m2)},
        "merge_points": {"answered_by_both": both, "label_agreement_where_both": agree / both if both else None,
                         "answered_by_judge1_only": only1, "answered_by_judge2_only": only2},
        "judge2_failed_windows": failed, "judge2_windows": windows,
        "point": {"judge1": t1.point(), "judge2": t2.point()},
        "bootstrap": {},
    }
    for seed in (0, 1, 2):
        res["bootstrap"][str(seed)] = st.bootstrap({"judge1": t1, "judge2": t2}, a.boot, seed, diff_pairs=[("judge2", "judge1")])
    m_ids = sorted(m1)
    tm1, tm2 = st.Table(rows_by_id(os.path.join(BASE_RUN, "scores.jsonl"), m_ids)), st.Table(rows_by_id(os.path.join(a.run, "scores.jsonl"), m_ids))
    res["on_judge1_mixed_traces"] = {"n": len(m_ids), "point": {"judge1": tm1.point(), "judge2": tm2.point()},
                                     "bootstrap_0": st.bootstrap({"judge1": tm1, "judge2": tm2}, a.boot, 0, diff_pairs=[("judge2", "judge1")])}
    res["n_boot"] = a.boot
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"mixed": res["mixed"], "merge_points": res["merge_points"]}, indent=1))


if __name__ == "__main__":
    main()
