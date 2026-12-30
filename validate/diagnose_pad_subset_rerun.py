"""Why the AMENDMENT-7 20-trace re-extraction is not bit-equal to pad-arm-1 (diagnosis, no model).

python3 validate/diagnose_pad_subset_rerun.py [--out results/pad-subset-rerun-1-diagnosis.json]

src/pad_layout.PadExtractor keeps one cache of pad-token keys and values per process and extends it on demand:
ensure_pads(p_max) runs the pads from the current cache length to p_max in blocks of 1,024 positions. So the block
partition of the pad prefix depends on which traces the process handled before, in which order. The first run
extracted the 144 mixed traces in one process (the first 144 lines of pad-arm-1/scores.jsonl, in order); the rerun
extracted only the 20 subset traces. This script replays both block partitions from the stored pad counts and tests
the prediction: a chunk's probe score is bit-equal in both runs if and only if the blocks covering its pad prefix
are the same in both runs. Reads stored scores only; imports nothing from src/ or scripts/.
"""
import argparse
import json
import os

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOCK = 1024  # src/features.py default, used by PadExtractor


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def replay(rows):
    """Blocks (start, stop) of the pad cache, built as the rows are processed in order."""
    blocks, have = [], 0
    for r in rows:
        p_max = max(r["pads"])
        for start in range(have, p_max, BLOCK):
            blocks.append((start, min(start + BLOCK, p_max)))
        have = max(have, p_max)
    return blocks


def covering(blocks, p):
    return [b for b in blocks if b[0] < p]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/pad-subset-rerun-1-diagnosis.json")
    a = ap.parse_args()
    ref = read_jsonl(os.path.join(PKG, "results/pad-arm-1/scores.jsonl"))
    new = read_jsonl(os.path.join(PKG, "results/pad-subset-rerun-1/scores.jsonl"))
    first_process = ref[:144]  # extract-mixed: one process, 144 mixed traces
    ref_by_id = {r["id"]: r for r in ref}
    assert all(r["id"] in {x["id"] for x in first_process} for r in new), "subset traces must come from the mixed phase"
    b_ref, b_new = replay(first_process), replay(new)
    table = {"predicted_equal_and_equal": 0, "predicted_equal_but_differs": 0,
             "predicted_differ_and_differs": 0, "predicted_differ_but_equal": 0}
    exact_pads, differ_pads = [], []
    for r in new:
        q = ref_by_id[r["id"]]
        for p, s_new, s_ref in zip(r["pads"], r["probe"], q["probe"]):
            same_blocks = covering(b_ref, p) == covering(b_new, p)
            equal = s_new == s_ref
            (exact_pads if equal else differ_pads).append(p)
            key = ("predicted_equal" if same_blocks else "predicted_differ") + ("_and_equal" if equal and same_blocks else
                                                                                 "_but_differs" if same_blocks else
                                                                                 "_and_differs" if not equal else "_but_equal")
            table[key] += 1
    first_split = next(i for i, (x, y) in enumerate(zip(b_ref, b_new)) if x != y)
    rec = {"label": "diagnosis (stored scores only)", "script": "validate/diagnose_pad_subset_rerun.py",
           "block": BLOCK, "chunks": len(exact_pads) + len(differ_pads),
           "bit_equal_chunks": len(exact_pads), "differing_chunks": len(differ_pads),
           "largest_pad_count_bit_equal": max(exact_pads), "smallest_pad_count_differing": min(differ_pads),
           "first_differing_block": {"first_run": b_ref[first_split], "rerun": b_new[first_split]},
           "prediction_table": table,
           "prediction_holds": table["predicted_equal_but_differs"] == 0 and table["predicted_differ_but_equal"] == 0}
    out = os.path.join(PKG, a.out)
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    print(json.dumps(rec))


if __name__ == "__main__":
    main()
