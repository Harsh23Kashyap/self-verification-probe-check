"""Count ledger from cohort-run-4 labels.jsonl: raw judge verdicts, merged chunks, labeled chunks.

A raw verdict is the judge's reply for one paragraph chunk of a trace before merging; merged
chunks are the labeled units the probe scores. Also transcribes the in-distribution diagonals
of the paper's Tables 11 to 15 (arXiv 2504.05419v1, pages 17 and 18) for the duplication check.
"""
import json
import sys

DIAGONALS = {
    "Table 11 (R1-Distill-Qwen-1.5B)": {"GSM8K": [0.82, 0.04], "MATH": [0.84, 0.03], "KnowLogic": [0.67, 0.07]},
    "Table 12 (R1-Distill-Qwen-7B)": {"GSM8K": [0.82, 0.04], "MATH": [0.84, 0.03], "KnowLogic": [0.67, 0.07]},
    "Table 13 (R1-Distill-Qwen-32B)": {"GSM8K": [0.82, 0.04], "MATH": [0.84, 0.03], "KnowLogic": [0.67, 0.07]},
    "Table 14 (R1-Distill-Llama-70B)": {"GSM8K": [0.82, 0.04], "MATH": [0.84, 0.03], "KnowLogic": [0.67, 0.07]},
    "Table 15 (QwQ-32B)": {"GSM8K": [0.82, 0.04], "MATH": [0.84, 0.03], "KnowLogic": [0.67, 0.07]},
}
TABLE1_MATH_ECE = {"R1-Distill-Llama-8B": 0.03, "R1-Distill-Llama-70B": 0.07, "R1-Distill-Qwen-1.5B": 0.04,
                   "R1-Distill-Qwen-7B": 0.03, "R1-Distill-Qwen-32B": 0.06, "QwQ-32B": 0.13}


def main(labels_path, out_path):
    rows = [json.loads(line) for line in open(labels_path)]
    raw = sum(r["n_raw_chunks"] for r in rows)
    out = {
        "source": labels_path,
        "traces": len(rows),
        "raw_verdicts_all": raw,
        "raw_verdicts_ids_0_to_338": sum(r["n_raw_chunks"] for r in rows if r["id"] <= 338),
        "raw_verdicts_ids_339_to_499": sum(r["n_raw_chunks"] for r in rows if r["id"] >= 339),
        "raw_verdicts_ids_0_to_11": sum(r["n_raw_chunks"] for r in rows if r["id"] <= 11),
        "verdict_entries_all": sum(len(r["verdicts"]) for r in rows),
        "merged_labeled_chunks_all": sum(len(r["labels"]) for r in rows),
        "traces_without_labeled_chunk": sum(1 for r in rows if not r["labels"]),
        "paper_tables_11_to_15_diagonals": DIAGONALS,
        "paper_diagonals_identical_across_five_tables": len({json.dumps(v, sort_keys=True) for v in DIAGONALS.values()}) == 1,
        "paper_table1_math_ece": TABLE1_MATH_ECE,
    }
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "paper_tables_11_to_15_diagonals"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
