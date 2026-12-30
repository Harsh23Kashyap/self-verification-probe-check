"""Test-set positive chunk rate implied by the paper's Table 9 row for R1-Distill-Qwen-1.5B on MATH.

With positive rate p, recall r and precision q, accuracy is 1 + p * (2r - 1 - r/q), so
p = (1 - accuracy) / (1 + r/q - 2r). The table prints two decimals, so each input is
swept over its rounding interval (plus or minus 0.005) to bound p.
"""
import itertools
import json
import sys

ACC, PREC, REC = 0.84, 0.84, 0.88


def implied_rate(acc, prec, rec):
    return (1 - acc) / (1 + rec / prec - 2 * rec)


def main(out_path):
    steps = [i / 100 * 0.01 - 0.005 for i in range(101)]
    rates = [implied_rate(ACC + a, PREC + b, REC + c) for a, b, c in itertools.product(steps, steps, steps)]
    out = {
        "source": "arXiv 2504.05419v1, Table 9, row R1-Distill-Qwen-1.5B, MATH columns",
        "inputs": {"accuracy": ACC, "precision": PREC, "recall": REC},
        "formula": "p = (1 - accuracy) / (1 + recall/precision - 2*recall)",
        "implied_test_positive_rate": implied_rate(ACC, PREC, REC),
        "rounding_range": {"lo": min(rates), "hi": max(rates), "grid_points_per_input": len(steps)},
        "paper_training_positive_rate_table4": 0.6846,
        "note": "derived from rounded table values; the probe's decision threshold is the paper's, not ours",
    }
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/table9-backout.json")
