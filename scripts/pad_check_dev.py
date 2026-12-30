"""Development-slice check for AMENDMENT-6, run before its seal.

1. Equivalence: for whole dev traces small enough to batch, the released computation
   (tokenizer padding, no mask, read -1) against PadExtractor's cached-pad method.
2. Throughput: seconds for one long dev prompt after a long pad run, to size the cohort run.
Writes results/dev/pad-layout-check.json (refuses to overwrite).
"""
import json
import os
import sys
import time

import numpy as np

import common
from src import probe
from src.features import prefix_texts
from src.pad_layout import PadExtractor

sys.path.insert(0, os.path.join(common.ROOT, "toolkit"))
from prt import integrity  # noqa: E402

CHECK_IDS = (28, 367, 337)
TIMING = (94, 32, 8000)


def main():
    out = os.path.join(common.PKG, "results", "dev", "pad-layout-check.json")
    labels = {r["id"]: r for r in common.read_jsonl(os.path.join(common.PKG, "results", "cohort-run-4", "labels.jsonl"))}
    dev = set(common.dev_ids())
    assert set(CHECK_IDS) <= dev and TIMING[0] in dev
    weights = probe.load_probe(common.PROBE_FILE)
    ex = PadExtractor(common.MODEL_DIR)
    rec = {"padding_side": ex.tok.padding_side, "pad_token_id": ex.pad_id, "traces": []}
    for i in CHECK_IDS:
        r = labels[i]
        texts = prefix_texts(r["question"], r["merged_chunks"])
        t0 = time.time()
        ref, L, side = ex.batched_reference(texts)
        t1 = time.time()
        mine, lengths, pads = ex.trace_features(r["question"], r["merged_chunks"], [L] * len(texts))
        t2 = time.time()
        p_ref, p_mine = probe.probe_probs(weights, ref), probe.probe_probs(weights, mine)
        rec["traces"].append({
            "id": i, "prompts": len(texts), "batch_tokens": int(L), "token_lengths": lengths, "pads": pads,
            "max_abs_state_diff": float(np.abs(ref - mine).max()), "state_scale": float(np.abs(ref).max()),
            "cosine_min": float(min(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b) for a, b in zip(ref, mine))),
            "max_abs_prob_diff": float(np.abs(p_ref - p_mine).max()),
            "seconds_batched": round(t1 - t0, 2), "seconds_cached": round(t2 - t1, 2),
        })
        print(json.dumps(rec["traces"][-1]), flush=True)
    i, k, p = TIMING
    r = labels[i]
    ids = ex.encode(prefix_texts(r["question"], r["merged_chunks"])[k])
    t0 = time.time()
    ex.ensure_pads(p)
    t1 = time.time()
    ex.left_padded_state(ids, p)
    t2 = time.time()
    rec["timing"] = {"id": i, "chunk": k, "prompt_tokens": len(ids), "pads": p, "seconds_pad_cache": round(t1 - t0, 2),
                     "seconds_prompt": round(t2 - t1, 2), "prompt_tokens_per_second": round(len(ids) / (t2 - t1), 1)}
    print(json.dumps(rec["timing"]), flush=True)
    with integrity.open_new(out) as f:
        json.dump(rec, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
