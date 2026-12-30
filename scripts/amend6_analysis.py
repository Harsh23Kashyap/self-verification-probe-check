"""AMENDMENT-6 analysis: the pad-position arm beside the last-real-token arm, plus intervals for the controls.

python amend6_analysis.py --stage extras <out.json>                 (cohort-run-4 only: controls, mixed-trace pooled AUC, rule relabel)
python amend6_analysis.py --stage mixed --pad <scores.jsonl> <out.json>   (adds the pad arm on the 144 mixed cohort traces)
python amend6_analysis.py --stage full  --pad <scores.jsonl> <out.json>   (adds the pad arm on the whole cohort)

All intervals: problem-cluster percentile bootstrap, 10,000 resamples, resampling streams 0, 1 and 2
(src/metrics.cluster_bootstrap, copies never pair). Paired differences use the same resample for both arms.
"""
import argparse
import json
import os

import numpy as np

import common
from src import labeling, metrics

SOURCE = os.path.join(common.PKG, "results", "cohort-run-4")
STREAMS = (0, 1, 2)
N_BOOT = 10000
FLOOR_TRACES, FLOOR_PAIRS = 60, 500


def arrays(rows, ids, field="probe", labels_by_id=None):
    s, y, g, q, tm = [], [], [], [], []
    for r in rows:
        if r["id"] not in ids:
            continue
        lab = labels_by_id[r["id"]] if labels_by_id else r["labels"]
        keep = [k for k, v in enumerate(lab) if v is not None]
        s += [r[field][k] for k in keep]
        y += [bool(lab[k]) for k in keep]
        g += [r["id"]] * len(keep)
        q += [r["probe_question_only"]] * len(keep)
        tm += [float(np.mean(r[field]))] * len(keep)
    return {k: np.asarray(v) for k, v in dict(s=s, y=y, g=g, q=q, tm=tm).items()}


def interval(fn, g):
    out = {}
    for st in STREAMS:
        _, lo, hi = metrics.cluster_bootstrap(fn, g, n_boot=N_BOOT, seed=st)
        out[str(st)] = {"lo": lo, "hi": hi}
    return out


def one_arm(t):
    y, g = t["y"], t["g"]
    stats = {
        "pooled_auc": lambda i, c: metrics.auc(t["s"][i], y[i]),
        "within_auc_pairs": lambda i, c: metrics.within_auc(t["s"][i], y[i], c, "pairs"),
        "within_auc_traces": lambda i, c: metrics.within_auc(t["s"][i], y[i], c, "groups"),
        "pooled_minus_within": lambda i, c: metrics.auc(t["s"][i], y[i]) - metrics.within_auc(t["s"][i], y[i], c, "pairs"),
    }
    within, total, mixed = metrics.pair_split(y, g)
    res = {"n_traces": int(len(np.unique(g))), "n_chunks": int(len(y)), "positive_rate": float(y.mean()),
           "traces_with_both_classes": mixed, "within_pairs": within, "all_pairs": total}
    for name, fn in stats.items():
        res[name] = {"point": fn(np.arange(len(y)), g), "ci": interval(fn, g)}
    return res


def paired(a, b):
    """b minus a on the same chunks (same labels and groups), each with the same resample."""
    assert np.array_equal(a["y"], b["y"]) and np.array_equal(a["g"], b["g"])
    y, g = a["y"], a["g"]

    def d(stat):
        return lambda i, c: stat(b, i, c) - stat(a, i, c)

    pooled = lambda t, i, c: metrics.auc(t["s"][i], y[i])
    within = lambda t, i, c: metrics.within_auc(t["s"][i], y[i], c, "pairs")
    gap = lambda t, i, c: pooled(t, i, c) - within(t, i, c)
    out = {}
    for name, stat in dict(pooled_auc=pooled, within_auc_pairs=within, pooled_minus_within=gap).items():
        fn = d(stat)
        out[name] = {"point": fn(np.arange(len(y)), g), "ci": interval(fn, g)}
    return out


def controls(t):
    y, g = t["y"], t["g"]
    fns = {
        "question_only_pooled_auc": lambda i, c: metrics.auc(t["q"][i], y[i]),
        "trace_mean_pooled_auc": lambda i, c: metrics.auc(t["tm"][i], y[i]),
        "trace_mean_minus_probe_pooled_auc": lambda i, c: metrics.auc(t["tm"][i], y[i]) - metrics.auc(t["s"][i], y[i]),
        "positive_rate": lambda i, c: float(y[i].mean()),
    }
    return {k: {"point": fn(np.arange(len(y)), g), "ci": interval(fn, g)} for k, fn in fns.items()}


def rule_labels(label_rows, ids):
    """Deterministic relabel of the judge's merged chunks: src/labeling.rule_label on each chunk's text."""
    out, sources = {}, {}
    for r in label_rows:
        if r["id"] not in ids or not r["labels"]:
            continue
        lab = []
        for chunk in r["merged_chunks"]:
            _, val, src = labeling.rule_label(chunk, r["answer"])
            sources[src] = sources.get(src, 0) + 1
            lab.append(None if val is None else bool(val))
        out[r["id"]] = lab
    return out, sources


def rule_arm(label_rows, rows_by_arm, cohort):
    rl, sources = rule_labels(label_rows, cohort)
    agree = n = 0
    for r in label_rows:
        if r["id"] in rl:
            for a, b in zip(r["labels"], rl[r["id"]]):
                if b is not None:
                    n += 1
                    agree += int(bool(a) == b)
    res = {"rule_sources": sources, "chunks_with_rule_label": n, "agreement_with_stored_labels": agree / n if n else None}
    present = set.intersection(*[{r["id"] for r in rows} for rows in rows_by_arm.values()])
    mixed_ids = {i for i, lab in rl.items() if i in present and True in lab and False in lab}
    for arm, rows in rows_by_arm.items():
        t = arrays(rows, mixed_ids, labels_by_id=rl)
        within, _, mixed = metrics.pair_split(t["y"], t["g"]) if len(t["y"]) else (0, 0, 0)
        entry = {"traces_with_both_classes": mixed, "within_pairs": within,
                 "floor_met": bool(mixed >= FLOOR_TRACES and within >= FLOOR_PAIRS)}
        if within:
            fn = lambda i, c, t=t: metrics.within_auc(t["s"][i], t["y"][i], c, "pairs")
            entry["within_auc_pairs"] = {"point": fn(np.arange(len(t["y"])), t["g"]), "ci": interval(fn, t["g"])}
        res[arm] = entry
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["extras", "mixed", "full"], required=True)
    ap.add_argument("--pad")
    ap.add_argument("out")
    a = ap.parse_args()
    cohort = set(common.cohort_ids())
    cur = common.read_jsonl(os.path.join(SOURCE, "scores.jsonl"))
    label_rows = common.read_jsonl(os.path.join(SOURCE, "labels.jsonl"))
    mixed = {r["id"] for r in cur if r["id"] in cohort and 0 < sum(r["labels"]) < len(r["labels"])}
    res = {"stage": a.stage, "n_boot": N_BOOT, "streams": list(STREAMS), "amendment": "AMENDMENT-6.md"}
    if a.stage == "extras":
        t_all = arrays(cur, cohort)
        res["current_arm_cohort_controls"] = controls(t_all)
        res["current_arm_cohort"] = one_arm(t_all)
        res["current_arm_mixed_traces"] = one_arm(arrays(cur, mixed))
        t500 = arrays(cur, {r["id"] for r in cur})
        res["current_arm_all_500_positive_rate"] = controls(t500)["positive_rate"]
        res["rule_relabel"] = rule_arm(label_rows, {"current": cur}, cohort)
    else:
        pad = common.read_jsonl(a.pad)
        pad_ids = {r["id"] for r in pad}
        ids = mixed if a.stage == "mixed" else cohort
        missing = sorted(ids - pad_ids)
        if missing:
            raise SystemExit(f"pad arm lacks {len(missing)} traces of the {a.stage} set")
        pad_by_id = {r["id"]: r for r in pad}
        pad_rows = [pad_by_id[r["id"]] for r in cur if r["id"] in pad_by_id]
        for r, p in zip([r for r in cur if r["id"] in pad_by_id], pad_rows):
            assert r["labels"] == p["labels"] and r["token_lengths"] == p["token_lengths"]
        tc, tp = arrays(cur, ids), arrays(pad_rows, ids)
        res["set"] = {"traces": len(ids & pad_ids), "label": "144 mixed cohort traces" if a.stage == "mixed" else "evaluation cohort"}
        res["current_arm"] = one_arm(tc)
        res["pad_arm"] = one_arm(tp)
        res["pad_minus_current"] = paired(tc, tp)
        res["pad_arm_pads"] = {"chunks": int(sum(len(p["pads"]) for p in pad_rows if p["id"] in ids)),
                               "zero_pad_chunks": int(sum(x == 0 for p in pad_rows if p["id"] in ids for x in p["pads"])),
                               "median_pad": float(np.median([x for p in pad_rows if p["id"] in ids for x in p["pads"]]))}
        res["rule_relabel"] = rule_arm(label_rows, {"current": cur, "pad": pad_rows}, ids)
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
        f.write("\n")
    print(json.dumps({k: v for k, v in res.items() if k in ("stage", "set")}))


if __name__ == "__main__":
    main()
