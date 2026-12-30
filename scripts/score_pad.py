"""AMENDMENT-6 pad-position arm: features at the released batch layout, scored by the released probe.

Reads the stored labels of results/cohort-run-4 (no judging) and the batch lengths implied by its
token_lengths, appends to <out>/scores.jsonl and saves <out>/features/<id>.npz. Traces already scored
are skipped, so an interrupted step resumes. --ids picks the order group: mixed (evaluation-cohort
traces with both classes), rest (every other trace with a labeled chunk).
probe_question_only is copied from cohort-run-4 (the released layout has no question-only state) so
that the sealed analyze.py reads this file unchanged.
"""
import argparse
import json
import os
import time

import numpy as np

import common
from src import probe
from src.pad_layout import PadExtractor, released_batches

SOURCE = os.path.join(common.PKG, "results", "cohort-run-4")


def groups():
    labels = [r for r in common.read_jsonl(os.path.join(SOURCE, "labels.jsonl")) if r["labels"]]
    scores = {r["id"]: r for r in common.read_jsonl(os.path.join(SOURCE, "scores.jsonl"))}
    cohort = set(common.cohort_ids())
    mixed = [r for r in labels if r["id"] in cohort and 0 < sum(r["labels"]) < len(r["labels"])]
    rest = [r for r in labels if r not in mixed]
    return {"mixed": mixed, "rest": rest}, scores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", choices=["mixed", "rest"], required=True)
    a = ap.parse_args()
    by_group, src_scores = groups()
    lengths = {i: r["token_lengths"] for i, r in src_scores.items()}
    layout = released_batches(lengths)
    path = os.path.join(a.out, "scores.jsonl")
    done = {r["id"] for r in common.read_jsonl(path)}
    todo = [r for r in by_group[a.ids] if r["id"] not in done]
    if not todo:
        return
    weights = probe.load_probe(common.PROBE_FILE)
    ex = PadExtractor(common.MODEL_DIR)
    os.makedirs(os.path.join(a.out, "features"), exist_ok=True)
    for r in todo:
        t0 = time.time()
        src = src_scores[r["id"]]
        cells = [layout[(r["id"], k)] for k in range(len(r["labels"]))]
        x, toks, pads = ex.trace_features(r["question"], r["merged_chunks"], [c[1] for c in cells])
        if toks != src["token_lengths"]:
            raise SystemExit(f"trace {r['id']}: token lengths differ from cohort-run-4")
        np.savez_compressed(os.path.join(a.out, "features", f"{r['id']}.npz"), chunks=x.astype(np.float16))
        rec = {
            "id": r["id"], "labels": r["labels"], "token_lengths": toks, "pads": pads,
            "batch": [[c[2], c[3]] for c in cells], "probe": probe.probe_probs(weights, x).tolist(),
            "probe_question_only": src["probe_question_only"], "question_only_from": "cohort-run-4",
            "seconds": round(time.time() - t0, 2),
        }
        with open(path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps({"id": r["id"], "chunks": len(toks), "max_pad": max(pads), "seconds": rec["seconds"]}), flush=True)


if __name__ == "__main__":
    main()
