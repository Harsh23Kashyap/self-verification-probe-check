"""Label step for AMENDMENT-9 (second judge family on the evaluation cohort) and AMENDMENT-10 (sealed judge on MATH-train).

The sealed scripts/label_traces.py runs unchanged (chunking, window prompt, parsing, math-verify, merge rule, resume
by skipping traces already in labels.jsonl). Only the judge call changes (scripts/judge_amend9_10.py) and, for
AMENDMENT-10, the rows: the released MATH-train completions of the same model instead of MATH-500.

python label_amend9_10.py --arm a9 --out <run dir>     (gemma2 judge, the 486 cohort traces)
python label_amend9_10.py --arm a10 --out <run dir>    (qwen2.5 judge, the 1,000 MATH-train traces)
"""
import argparse
import json
import os
import sys

import common
import judge_amend9_10
import label_traces

TRAIN_FILE = os.path.join(os.path.dirname(common.COT_FILE), "DeepSeek-R1-Distill-Qwen-1.5B_math-train_rollout_temperature0.6.jsonl")
ARMS = {"a9": ("gemma2:9b-instruct-q4_K_M", "cohort"), "a10": ("qwen2.5:7b-instruct-q4_K_M", "all")}


def load_train_rows():
    with open(TRAIN_FILE) as f:
        rows = [json.loads(line) for line in f]
    for i, r in enumerate(rows):
        if int(r["id"]) != i:
            raise ValueError(f"MATH-train row {i} has id {r['id']}")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=sorted(ARMS), required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    model, split = ARMS[a.arm]
    problems = judge_amend9_10.server_problems(model)
    if problems:
        print("refusing to label:\n  " + "\n  ".join(problems), flush=True)
        return 2
    os.makedirs(a.out, exist_ok=True)
    judge_amend9_10.install(model, a.out)
    if a.arm == "a10":
        common.load_rows = load_train_rows
    print(json.dumps({"arm": a.arm, "model": model, "digest": judge_amend9_10.DIGESTS[model], "split": split,
                      "num_ctx": judge_amend9_10.NUM_CTX, "server": judge_amend9_10.BASE}), flush=True)
    sys.argv = [sys.argv[0], "--split", split, "--out", a.out]
    label_traces.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
