"""Chunk released MATH-500 traces and label each chunk with the local judge.

Appends one JSON line per trace to <out>/labels.jsonl and skips traces already there,
so an interrupted run resumes without redoing or overwriting finished traces.
"""
import argparse
import json
import os
import time

import common
from src import chunking, labeling


def label_one(row):
    trace = chunking.reasoning_text(row["completion"])
    chunks = chunking.split_chunks(trace)
    t0 = time.time()
    verdicts, raws, failed = labeling.judge_trace(row["instruction"], row["answer"], chunks)
    results, sources, symbolic = [], [], []
    for v in verdicts:
        lab, src = labeling.final_label(v, row["answer"])
        results.append(lab)
        sources.append(src)
        symbolic.append(labeling.symbolic_check(v["result"], row["answer"]) if v["result"] is not None else None)
    merged, labels = chunking.merge_to_answered(chunks, results)
    return {
        "id": int(row["id"]), "question": row["instruction"], "answer": row["answer"],
        "closed_think": "</think>" in row["completion"], "n_raw_chunks": len(chunks),
        "verdicts": verdicts, "symbolic": symbolic, "label_sources": sources, "raw_replies": raws,
        "failed_windows": failed, "judge_seconds": round(time.time() - t0, 1),
        "merged_chunks": merged, "labels": labels,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "cohort", "all"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = common.load_rows()
    ids = {"dev": common.dev_ids, "cohort": common.cohort_ids, "all": lambda n: list(range(n))}[a.split](len(rows))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "labels.jsonl")
    done = {r["id"] for r in common.read_jsonl(path)}
    for i in ids:
        if i in done:
            continue
        t0 = time.time()
        rec = label_one(rows[i])
        with open(path, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(json.dumps({"id": i, "raw": rec["n_raw_chunks"], "merged": len(rec["merged_chunks"]),
                          "pos": sum(rec["labels"]), "seconds": round(time.time() - t0, 1)}), flush=True)


if __name__ == "__main__":
    main()
