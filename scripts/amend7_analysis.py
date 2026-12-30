"""AMENDMENT-7: the AMENDMENT-6 `full` stage with its completeness check corrected. No feature is re-extracted.

python amend7_analysis.py --pad <scores.jsonl> <out.json>

The sealed amend6_analysis.py required every one of the 486 evaluation-cohort ids in the pad arm. Two cohort
traces (106 and 437) end with no labeled chunk, so neither arm scores them, and the check failed on a complete
pad arm. Here the pad arm must hold every cohort trace that cohort-run-4 scored (484) and no trace that
cohort-run-4 did not score. Everything after the check calls the sealed AMENDMENT-6 functions unchanged, on the
same id set the sealed code passes them (the 486 cohort ids).
"""
import argparse
import json
import os

import numpy as np

import amend6_analysis as A6
import common


def completeness(cohort, cur_ids, pad_ids):
    """Problems with the pad arm's trace set, and the counts behind them."""
    expected = cohort & cur_ids
    missing = sorted(expected - pad_ids)
    extra = sorted(pad_ids - cur_ids)
    problems = []
    if missing:
        problems.append(f"pad arm lacks {len(missing)} scored traces of the evaluation cohort: {missing[:10]}")
    if extra:
        problems.append(f"pad arm has {len(extra)} traces that cohort-run-4 did not score: {extra[:10]}")
    counts = {"cohort_ids": len(cohort), "cohort_scored_in_cohort_run_4": len(expected),
              "cohort_unscored": sorted(cohort - cur_ids), "pad_arm_traces": len(pad_ids),
              "pad_arm_cohort_traces": len(cohort & pad_ids)}
    return problems, counts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pad", required=True)
    ap.add_argument("out")
    a = ap.parse_args(argv)
    cohort = set(common.cohort_ids())
    cur = common.read_jsonl(os.path.join(A6.SOURCE, "scores.jsonl"))
    label_rows = common.read_jsonl(os.path.join(A6.SOURCE, "labels.jsonl"))
    pad = common.read_jsonl(a.pad)
    cur_ids, pad_ids = {r["id"] for r in cur}, {r["id"] for r in pad}
    problems, counts = completeness(cohort, cur_ids, pad_ids)
    if problems:
        raise SystemExit("; ".join(problems))
    # from here on, the sealed AMENDMENT-6 `full` branch, line for line
    ids = cohort
    pad_by_id = {r["id"]: r for r in pad}
    pad_rows = [pad_by_id[r["id"]] for r in cur if r["id"] in pad_by_id]
    for r, p in zip([r for r in cur if r["id"] in pad_by_id], pad_rows):
        assert r["labels"] == p["labels"] and r["token_lengths"] == p["token_lengths"]
    tc, tp = A6.arrays(cur, ids), A6.arrays(pad_rows, ids)
    res = {"stage": "full", "n_boot": A6.N_BOOT, "streams": list(A6.STREAMS), "amendment": "AMENDMENT-7.md",
           "endpoints_of": "AMENDMENT-6.md", "completeness": counts}
    res["set"] = {"traces": len(ids & pad_ids), "label": "evaluation cohort"}
    res["current_arm"] = A6.one_arm(tc)
    res["pad_arm"] = A6.one_arm(tp)
    res["pad_minus_current"] = A6.paired(tc, tp)
    res["pad_arm_pads"] = {"chunks": int(sum(len(p["pads"]) for p in pad_rows if p["id"] in ids)),
                           "zero_pad_chunks": int(sum(x == 0 for p in pad_rows if p["id"] in ids for x in p["pads"])),
                           "median_pad": float(np.median([x for p in pad_rows if p["id"] in ids for x in p["pads"]]))}
    res["rule_relabel"] = A6.rule_arm(label_rows, {"current": cur, "pad": pad_rows}, ids)
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
        f.write("\n")
    print(json.dumps({k: v for k, v in res.items() if k in ("stage", "set", "completeness")}))
    return 0


if __name__ == "__main__":
    main()
