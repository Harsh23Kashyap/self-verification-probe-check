"""Hidden states for every labeled chunk and question, scored by the released MATH probe.

Reads <out>/labels.jsonl, appends to <out>/scores.jsonl and saves features as
<out>/features/<id>.npz. Traces already scored are skipped.
"""
import argparse
import json
import os
import time

import numpy as np

import common
from src import features, probe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    labels = [r for r in common.read_jsonl(os.path.join(a.out, "labels.jsonl")) if r["labels"]]
    path = os.path.join(a.out, "scores.jsonl")
    done = {r["id"] for r in common.read_jsonl(path)}
    todo = [r for r in labels if r["id"] not in done][: a.limit or None]
    if not todo:
        return
    weights = probe.load_probe(common.PROBE_FILE)
    ex = features.Extractor(common.MODEL_DIR)
    os.makedirs(os.path.join(a.out, "features"), exist_ok=True)
    for r in todo:
        t0 = time.time()
        chunk_x, q_x, lengths, n_sep = ex.trace_features(r["question"], r["merged_chunks"])
        np.savez_compressed(os.path.join(a.out, "features", f"{r['id']}.npz"), chunks=chunk_x.astype(np.float16), question=q_x.astype(np.float16))
        rec = {
            "id": r["id"], "labels": r["labels"], "token_lengths": lengths, "separate_passes": n_sep,
            "probe": probe.probe_probs(weights, chunk_x).tolist(),
            "probe_question_only": float(probe.probe_probs(weights, q_x[None])[0]),
            "seconds": round(time.time() - t0, 2),
        }
        with open(path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps({"id": r["id"], "chunks": len(lengths), "max_tokens": max(lengths), "seconds": rec["seconds"]}), flush=True)


if __name__ == "__main__":
    main()
