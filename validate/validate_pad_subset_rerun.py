"""Second implementation for the AMENDMENT-7 20-trace clean rerun of the pad arm.

python3 validate/validate_pad_subset_rerun.py [--rerun results/pad-subset-rerun-1] [--out results/pad-subset-rerun-1-validation.json]

From raw outputs only (pad-arm-1 and rerun scores.jsonl, feature .npz files, the rerun's compare.json, AMENDMENT-7.md):
redraws the subset (the 144 mixed cohort traces of cohort-run-4 sorted by id, numpy default_rng(2917), 20 without
replacement) and checks it against the ids AMENDMENT-7.md lists; compares token lengths, pads, batch cells, labels and
probe scores of every chunk exactly; recomputes the largest probe and feature differences, pooled and pair-weighted
within-trace AUC of both runs and their largest difference, and the 0.005 tolerance verdict; checks every compare.json
field against these. Planted corruptions (reorder, score change, membership change, label flip) must be rejected.
Arithmetic comes from validate/validate_amendment6.py; nothing from src/ or scripts/ is imported.
"""
import argparse
import copy
import json
import os
import re
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_amendment6 as V  # noqa: E402  (validator arithmetic only)

PKG = V.PKG
REF = "results/pad-arm-1"
SEED, N = 2917, 20


def sealed_ids():
    text = open(os.path.join(PKG, "AMENDMENT-7.md")).read()
    m = re.search(r"20 drawn without replacement: ([\d, ]+) \(", text)
    return [int(x) for x in m.group(1).split(",")]


def drawn_ids(cur):
    cohort = set(range(500)) - V.DEV - V.SMOKE
    mixed = sorted(r["id"] for r in cur if r["id"] in cohort and 0 < sum(map(bool, r["labels"])) < len(r["labels"]))
    rng = np.random.default_rng(SEED)
    return sorted(int(mixed[i]) for i in rng.choice(len(mixed), N, replace=False)), len(mixed)


def aucs(rows, ids):
    p = V.point(V.trace_tables(sorted(rows, key=lambda r: r["id"]), set(ids)))
    return {"pooled_auc": p["pooled_auc"], "within_auc_pairs": p["within_auc_pairs"]}


def run_checks(d):
    c = V.Checks()
    ids, n_mixed = drawn_ids(d["cur"])
    c.equal("subset: mixed pool size", n_mixed, 144)
    c.equal("subset: redrawn ids equal AMENDMENT-7.md", ids, d["sealed"])
    new_ids = [r["id"] for r in d["new"]]
    c.equal("rerun rows: ids in run order equal the subset", new_ids, ids)
    ref = {r["id"]: r for r in d["ref"]}
    exact, pmax, fmax, chunks = 0, 0.0, 0.0, 0
    for r in d["new"]:
        q = ref.get(r["id"])
        if q is None:
            c.add(f"trace {r['id']}: present in pad-arm-1", False, "missing")
            continue
        for k in ("labels", "token_lengths", "pads", "batch"):
            c.equal(f"trace {r['id']}: {k} equal pad-arm-1", r[k], q[k])
        a, b = np.asarray(q["probe"], float), np.asarray(r["probe"], float)
        same = a.shape == b.shape and bool(np.array_equal(a, b))
        exact += same
        pmax = max(pmax, float(np.max(np.abs(a - b))) if a.shape == b.shape else float("inf"))
        fmax = max(fmax, float(np.max(np.abs(d["ref_x"][r["id"]].astype(np.float32) - d["new_x"][r["id"]].astype(np.float32)))))
        chunks += len(r["probe"])
    ar, an = aucs(d["ref"], ids), aucs(d["new"], ids)
    adiff = max(abs(ar[k] - an[k]) for k in ar)
    cm = d["compare"]
    c.equal("compare.json: ids", cm["ids"], ids)
    c.equal("compare.json: traces", cm["traces"], len(ids))
    c.equal("compare.json: chunks", cm["chunks"], chunks)
    c.equal("compare.json: traces_probe_exact", cm["traces_probe_exact"], exact)
    c.close("compare.json: probe_max_abs_diff", pmax, cm["probe_max_abs_diff"])
    c.close("compare.json: features_max_abs_diff", fmax, cm["features_max_abs_diff"])
    for k in ar:
        c.close(f"compare.json: reference {k}", ar[k], cm["reference_aucs"][k])
        c.close(f"compare.json: rerun {k}", an[k], cm["rerun_aucs"][k])
    c.close("compare.json: auc_max_abs_diff", adiff, cm["auc_max_abs_diff"])
    c.equal("compare.json: within_tolerance_0_005", cm["within_tolerance_0_005"], adiff <= 0.005)
    c.add("rerun within PROTOCOL.md tolerance (AUCs within 0.005)", adiff <= 0.005, f"largest AUC difference {adiff:.3g}")
    d["summary"] = {"traces": len(ids), "chunks": chunks, "traces_probe_exact": exact, "probe_max_abs_diff": pmax,
                    "features_max_abs_diff": fmax, "reference_aucs": ar, "rerun_aucs": an, "auc_max_abs_diff": adiff}
    return c.items


def c_reorder(d):
    d["new"] = d["new"][1:] + d["new"][:1]


def c_score(d):
    r = d["new"][0]
    r["probe"][0] = r["probe"][0] + 0.25 if r["probe"][0] < 0.7 else r["probe"][0] - 0.25


def c_member(d):
    d["new"] = d["new"][:-1]


def c_label(d):
    d["new"][0]["labels"][0] = not d["new"][0]["labels"][0]


CORRUPTIONS = [("reorder: first rerun row moved to the end", c_reorder), ("score change on one chunk", c_score),
               ("membership: last rerun row dropped", c_member), ("label flip on one chunk", c_label)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun", default="results/pad-subset-rerun-1")
    ap.add_argument("--out", default="results/pad-subset-rerun-1-validation.json")
    a = ap.parse_args()
    t0 = time.time()
    rdir = os.path.join(PKG, a.rerun)
    if not os.path.exists(os.path.join(rdir, "compare.json")):
        sys.exit(f"refusing: {a.rerun}/compare.json does not exist, so the rerun has not finished")
    new = V.read_jsonl(os.path.join(rdir, "scores.jsonl"))
    keep = {r["id"] for r in new}
    ref = [r for r in V.read_jsonl(os.path.join(PKG, REF, "scores.jsonl")) if r["id"] in keep]
    load = lambda base, i: np.load(os.path.join(base, "features", f"{i}.npz"))["chunks"]
    d = {"cur": V.read_jsonl(os.path.join(PKG, V.RUN, "scores.jsonl")), "sealed": sealed_ids(), "new": new, "ref": ref,
         "ref_x": {i: load(os.path.join(PKG, REF), i) for i in keep}, "new_x": {i: load(rdir, i) for i in keep},
         "compare": json.load(open(os.path.join(rdir, "compare.json")))}
    checks = run_checks(d)
    tests = []
    for name, fn in CORRUPTIONS:
        dd = copy.deepcopy(d)
        fn(dd)
        failed = [i["name"] for i in run_checks(dd) if not i["ok"]]
        tests.append({"name": name, "rejected": bool(failed), "failed_checks": failed[:6]})
    passed = all(i["ok"] for i in checks) and all(t["rejected"] for t in tests)
    inputs = {os.path.relpath(p, PKG): V.sha256(p) for p in (os.path.join(rdir, "scores.jsonl"), os.path.join(rdir, "compare.json"),
                                                            os.path.join(PKG, REF, "scores.jsonl"), os.path.join(PKG, "AMENDMENT-7.md"))}
    rec = {"validator": "validate/validate_pad_subset_rerun.py", "label": "separately implemented local validation (second implementation)",
           "mode": f"AMENDMENT-7 20-trace pad-arm clean rerun ({a.rerun})", "inputs": inputs, "passed": passed,
           "checks": checks, "corruption_tests": tests, "recomputed": d["summary"], "seconds": round(time.time() - t0, 1)}
    out = a.out if os.path.isabs(a.out) else os.path.join(PKG, a.out)
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    print(json.dumps({"passed": passed, "checks": f"{sum(i['ok'] for i in checks)} of {len(checks)}",
                      "corruptions_rejected": f"{sum(t['rejected'] for t in tests)} of {len(tests)}", **d["summary"]}))
    for i in checks:
        if not i["ok"]:
            print("FAIL", i["name"], i["detail"])
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
