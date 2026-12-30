"""Fix round 2 paired intervals from stored scores (no model call, no new labels).

1. Question-only minus probe pooled AUC on the cohort (cohort-run-4 scores).
2. Padded minus last-real-token trace-weighted within-trace AUC (pad-arm-1 vs cohort-run-4 scores).
Problem-cluster bootstrap, 10,000 resamples, resampling streams 0, 1 and 2. Writes results/paired-intervals-r2.json.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import amend9_10_stats as st  # noqa: E402

PKG = common.PKG


def rows(run):
    cohort = set(common.cohort_ids())
    out = {int(r["id"]): r for r in common.read_jsonl(os.path.join(PKG, "results", run, "scores.jsonl")) if int(r["id"]) in cohort}
    return out


def main():
    cur = rows("cohort-run-4")
    pad = rows("pad-arm-1")
    ids = sorted(cur)
    assert ids == sorted(pad), "layouts must cover the same traces"
    for i in ids:
        assert cur[i]["labels"] == pad[i]["labels"], i
    cur_rows = [cur[i] for i in ids]
    pad_rows = [pad[i] for i in ids]
    q_rows = [dict(r, qscore=[r["probe_question_only"]] * len(r["labels"])) for r in cur_rows]
    tables = {"probe": st.Table(cur_rows), "question_only": st.Table(q_rows, score_key="qscore"),
              "padded": st.Table(pad_rows)}
    points = {k: t.point() for k, t in tables.items()}
    assert abs(points["question_only"]["pooled_auc"] - points["probe"]["question_only_pooled_auc"]) < 1e-12
    out = {"n_traces": len(ids), "n_boot": 10000, "points": points, "streams": {}}
    for seed in (0, 1, 2):
        b = st.bootstrap(tables, n_boot=10000, seed=seed,
                         diff_pairs=[("question_only", "probe"), ("padded", "probe")])
        out["streams"][str(seed)] = {
            "question_only_minus_probe_pooled": b["question_only_minus_probe"]["pooled_auc"],
            "padded_minus_last_real_within_traces": b["padded_minus_probe"]["within_auc_traces"],
            "padded_minus_last_real_within_pairs": b["padded_minus_probe"]["within_auc_pairs"],
            "padded_minus_last_real_pooled": b["padded_minus_probe"]["pooled_auc"],
        }
    out["point_differences"] = {
        "question_only_minus_probe_pooled": points["question_only"]["pooled_auc"] - points["probe"]["pooled_auc"],
        "padded_minus_last_real_within_traces": points["padded"]["within_auc_traces"] - points["probe"]["within_auc_traces"],
        "padded_minus_last_real_within_pairs": points["padded"]["within_auc_pairs"] - points["probe"]["within_auc_pairs"],
    }
    every = {int(r["id"]): r for r in common.read_jsonl(os.path.join(PKG, "results", "cohort-run-4", "scores.jsonl"))}
    n_all = sum(len(r["labels"]) for r in every.values())
    # Paper Table 4, MATH-500 test split for this model (transcribed; also in CLAIMS.md C10).
    paper_chunks, paper_problems = 4089, 495
    out["chunk_gap"] = {"ours_traces_scored": len(every), "ours_chunks": n_all,
                        "ours_chunks_per_trace": n_all / len(every),
                        "cohort_chunks_per_trace": points["probe"]["chunks_per_trace"],
                        "paper_problems": paper_problems, "paper_chunks": paper_chunks,
                        "paper_chunks_per_trace": paper_chunks / paper_problems,
                        "ours_over_paper_per_trace": (n_all / len(every)) / (paper_chunks / paper_problems),
                        "fewer_per_trace_fraction": 1 - (n_all / len(every)) / (paper_chunks / paper_problems)}
    path = os.path.join(PKG, "results", "paired-intervals-r2.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"point_differences": out["point_differences"],
                      "stream0": out["streams"]["0"]}, indent=1))


if __name__ == "__main__":
    main()
