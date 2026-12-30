"""AMENDMENT-7 clean rerun of the pad arm on a sealed subset: re-extract 20 mixed traces and compare with pad-arm-1.

python rerun_pad_subset.py --out results/pad-subset-rerun-1

The subset is drawn from the 144 mixed evaluation-cohort traces, sorted by id, with numpy default_rng(2917),
20 without replacement. Features and scores come from the sealed AMENDMENT-6 code (score_pad.groups,
src/pad_layout.released_batches and PadExtractor, src/probe). Writes <out>/scores.jsonl and <out>/compare.json:
per trace, whether token lengths, pads, batch cells and probe scores equal pad-arm-1 exactly, the largest absolute
probe difference and the largest absolute difference of the stored float16 features; on the 20 traces together,
pooled and pair-weighted within-trace AUC of both runs (PROTOCOL.md rerun tolerance: agree within 0.005).
"""
import argparse
import json
import os
import time

import numpy as np

import common
import score_pad
from src import metrics, probe
from src.pad_layout import PadExtractor, released_batches

SUBSET_SEED, SUBSET_N = 2917, 20
REFERENCE = os.path.join(common.PKG, "results", "pad-arm-1")


def subset_ids():
    by_group, _ = score_pad.groups()
    mixed = sorted(r["id"] for r in by_group["mixed"])
    rng = np.random.default_rng(SUBSET_SEED)
    return sorted(int(mixed[i]) for i in rng.choice(len(mixed), SUBSET_N, replace=False))


def compare(ref, new, ref_x, new_x):
    p_ref, p_new = np.asarray(ref["probe"]), np.asarray(new["probe"])
    return {"id": new["id"], "chunks": len(new["probe"]),
            "token_lengths_equal": ref["token_lengths"] == new["token_lengths"],
            "pads_equal": ref["pads"] == new["pads"], "batch_equal": ref["batch"] == new["batch"],
            "probe_exact": bool(np.array_equal(p_ref, p_new)),
            "probe_max_abs_diff": float(np.max(np.abs(p_ref - p_new))),
            "features_max_abs_diff": float(np.max(np.abs(ref_x.astype(np.float32) - new_x.astype(np.float32))))}


def subset_aucs(rows):
    s, y, g = [], [], []
    for r in rows:
        keep = [k for k, v in enumerate(r["labels"]) if v is not None]
        s += [r["probe"][k] for k in keep]
        y += [bool(r["labels"][k]) for k in keep]
        g += [r["id"]] * len(keep)
    s, y, g = np.asarray(s), np.asarray(y), np.asarray(g)
    return {"pooled_auc": float(metrics.auc(s, y)), "within_auc_pairs": float(metrics.within_auc(s, y, g, "pairs"))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.makedirs(os.path.join(a.out, "features"))  # refuses an existing run directory
    ids = subset_ids()
    by_group, src_scores = score_pad.groups()
    rows = {r["id"]: r for r in by_group["mixed"]}
    layout = released_batches({i: r["token_lengths"] for i, r in src_scores.items()})
    ref_rows = {r["id"]: r for r in common.read_jsonl(os.path.join(REFERENCE, "scores.jsonl"))}
    weights = probe.load_probe(common.PROBE_FILE)
    ex = PadExtractor(common.MODEL_DIR)
    results, new_rows = [], []
    for i in ids:
        t0 = time.time()
        r, src = rows[i], src_scores[i]
        cells = [layout[(i, k)] for k in range(len(r["labels"]))]
        x, toks, pads = ex.trace_features(r["question"], r["merged_chunks"], [c[1] for c in cells])
        x16 = x.astype(np.float16)
        np.savez_compressed(os.path.join(a.out, "features", f"{i}.npz"), chunks=x16)
        rec = {"id": i, "labels": r["labels"], "token_lengths": toks, "pads": pads,
               "batch": [[c[2], c[3]] for c in cells], "probe": probe.probe_probs(weights, x).tolist(),
               "probe_question_only": src["probe_question_only"], "question_only_from": "cohort-run-4",
               "seconds": round(time.time() - t0, 2)}
        with open(os.path.join(a.out, "scores.jsonl"), "a") as f:
            f.write(json.dumps(rec) + "\n")
        ref_x = np.load(os.path.join(REFERENCE, "features", f"{i}.npz"))["chunks"]
        results.append(compare(ref_rows[i], rec, ref_x, x16))
        new_rows.append(rec)
        print(json.dumps({"id": i, "chunks": len(toks), "seconds": rec["seconds"]}), flush=True)
    summary = {"subset_seed": SUBSET_SEED, "ids": ids, "traces": len(results), "chunks": sum(c["chunks"] for c in results),
               "all_structure_equal": all(c["token_lengths_equal"] and c["pads_equal"] and c["batch_equal"] for c in results),
               "traces_probe_exact": sum(c["probe_exact"] for c in results),
               "probe_max_abs_diff": max(c["probe_max_abs_diff"] for c in results),
               "features_max_abs_diff": max(c["features_max_abs_diff"] for c in results),
               "reference_aucs": subset_aucs([ref_rows[i] for i in ids]), "rerun_aucs": subset_aucs(new_rows)}
    summary["auc_max_abs_diff"] = max(abs(summary["reference_aucs"][k] - summary["rerun_aucs"][k]) for k in summary["rerun_aucs"])
    summary["within_tolerance_0_005"] = summary["auc_max_abs_diff"] <= 0.005
    summary["per_trace"] = results
    with open(os.path.join(a.out, "compare.json"), "x") as f:
        json.dump(summary, f, indent=1)
        f.write("\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_trace"}))
    return 0


if __name__ == "__main__":
    main()
