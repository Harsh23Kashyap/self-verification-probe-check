"""Compare the clean rerun of the AMENDMENT-6 extras phase with the first run, by PROTOCOL.md's rerun rules.

python3 validate/compare_rerun_a6.py <first.json> <rerun.json> <out.json> --environment "..." --command "..." [--command ...]

Counts must match exactly. Pooled and within-trace AUC points (and the differences built from them) within 0.005,
bootstrap bounds within 0.01 (PROTOCOL.md, Clean rerun). The largest absolute difference is reported as well:
the extras phase reads stored files only, so any nonzero difference would come from the code or the environment.
"""
import argparse
import json
import os
import sys

POINT_TOL, BOUND_TOL = 0.005, 0.01
COUNT_KEYS = {"n_traces", "n_chunks", "traces_with_both_classes", "within_pairs", "all_pairs", "chunks_with_rule_label",
              "n_boot", "no_result", "math_verify", "floor_met"}
SKIP = {"stage", "amendment", "streams"}


def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in SKIP and not path:
                continue
            if k not in a or k not in b:
                out.append({"field": f"{path}/{k}", "kind": "missing", "first": k in a, "rerun": k in b})
                continue
            walk(a[k], b[k], f"{path}/{k}", out)
        return
    if isinstance(a, list) or isinstance(b, list):
        out.append({"field": path, "kind": "exact", "first": a, "rerun": b, "ok": a == b, "diff": 0.0 if a == b else None})
        return
    key = path.rsplit("/", 1)[-1]
    # text fields (e.g. AMENDMENT-7's endpoints_of, set/label) are compared exactly; the 12 Dec chain stopped here
    if isinstance(a, str) or isinstance(b, str) or a is None or b is None:
        out.append({"field": path, "kind": "exact", "first": a, "rerun": b, "ok": a == b, "diff": 0.0 if a == b else None})
        return
    if isinstance(a, bool) or isinstance(b, bool) or key in COUNT_KEYS or isinstance(a, int) and isinstance(b, int):
        out.append({"field": path, "kind": "exact", "first": a, "rerun": b, "ok": a == b, "diff": 0.0 if a == b else None})
        return
    tol = BOUND_TOL if "/ci/" in path else POINT_TOL
    diff = abs(float(a) - float(b))
    out.append({"field": path, "kind": f"tolerance {tol}", "first": a, "rerun": b, "ok": diff <= tol, "diff": diff})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("first")
    ap.add_argument("rerun")
    ap.add_argument("out")
    ap.add_argument("--environment", required=True)
    ap.add_argument("--command", action="append", default=[])
    ap.add_argument("--scope", default="AMENDMENT-6 extras phase (no model): scripts/amend6_analysis.py --stage extras")
    a = ap.parse_args()
    A, B = json.load(open(a.first)), json.load(open(a.rerun))
    rows = []
    walk(A, B, "", rows)
    diffs = [r for r in rows if not r.get("ok", False)]
    num = [r["diff"] for r in rows if isinstance(r.get("diff"), float)]
    rec = {"label": "clean rerun", "scope": a.scope,
           "environment": a.environment, "commands": a.command,
           "first_run": os.path.relpath(a.first), "rerun_output": os.path.relpath(a.rerun),
           "compared": [r["field"] for r in rows], "n_compared": len(rows),
           "excluded_fields": ["stage", "amendment", "streams (checked equal by the validator)", "receipts", "console logs", "seconds"],
           "tolerances": {"counts": "exact", "points": POINT_TOL, "bootstrap_bounds": BOUND_TOL},
           "max_abs_difference": max(num) if num else None,
           "matched": not diffs, "differences": diffs}
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists; a rerun record is never overwritten")
    with open(a.out, "x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    print(json.dumps({"matched": rec["matched"], "compared": len(rows), "differences": len(diffs), "max_abs_difference": rec["max_abs_difference"]}))
    return 0 if rec["matched"] else 1


if __name__ == "__main__":
    sys.exit(main())
