"""Compare a clean rerun directory with the first run by the PROTOCOL.md "Rerun tolerance" rules.

Written by the rerunner; reads only the raw outputs (scores.jsonl, analysis*.json) and imports no package code.

Rules (PROTOCOL.md, Rerun tolerance):
  - labels must match exactly, id by id and chunk by chunk;
  - pooled and within-trace ROC-AUC must agree within 0.005;
  - every bootstrap bound must agree within 0.01;
  - if labels are not identical, the label agreement rate is reported and the endpoint D
    (pooled minus within-trace AUC) must agree within 0.02 instead of the 0.005 AUC rule.
Counts (traces, chunks, pairs) are compared exactly when labels match. Timings are excluded.
labels.jsonl is compared too, id by id over every trace (scores.jsonl leaves out traces with no labeled chunk).
AMENDMENT-5 descriptive check (changes no rule): label agreement reported separately for ids 0 to 338
(first run labeled on the shared server) and ids 339 to 499 (dedicated server in both runs).

Usage:
  python validate/compare_rerun.py --first results/cohort-run-3 --rerun results/cohort-rerun-1 \
      --out results/rerun.json --environment "..." --command "..." [--command "..."]
  python validate/compare_rerun.py --selftest results/dev   # checks the comparator, writes nothing
"""
import argparse
import copy
import glob
import json
import os
import sys

AUC_TOL = 0.005
BOOT_TOL = 0.01
D_TOL_IF_LABELS_DIFFER = 0.02
AUC_FIELDS = ("pooled_auc", "within_auc_pairs")
COUNT_FIELDS = ("n_traces", "n_chunks", "traces_with_both_classes", "within_pairs", "all_pairs")
EXCLUDED = ["seconds", "receipts/*", "progress.jsonl seconds", "console logs", "labels.jsonl judge_seconds and raw_replies"]
SPLITS = {"ids 0 to 338 (first run: shared server 11434; rerun: dedicated 11436)": (0, 338),
          "ids 339 to 499 (both runs: dedicated server 11436)": (339, 499)}


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_run(run_dir):
    scores = read_jsonl(os.path.join(run_dir, "scores.jsonl"))
    analyses = {}
    for p in sorted(glob.glob(os.path.join(run_dir, "analysis*.json"))):
        with open(p) as f:
            analyses[os.path.basename(p)] = json.load(f)
    lab_path = os.path.join(run_dir, "labels.jsonl")
    labels = read_jsonl(lab_path) if os.path.exists(lab_path) else None
    return {"scores": scores, "analyses": analyses, "labels": labels}


def label_split(first_rows, rerun_rows, lo, hi):
    """Descriptive agreement of merged labels and raw judge verdicts for ids lo..hi (no interval, no rule)."""
    by_b = {r["id"]: r for r in rerun_rows}
    out = {"traces": 0, "traces_identical_labels": 0, "chunks": 0, "chunks_agree": 0,
           "raw_chunks": 0, "raw_verdicts_agree": 0, "traces_missing_in_rerun": 0}
    for r in first_rows:
        if not lo <= r["id"] <= hi:
            continue
        s = by_b.get(r["id"])
        if s is None:
            out["traces_missing_in_rerun"] += 1
            continue
        out["traces"] += 1
        la, lb = r["labels"], s["labels"]
        out["chunks"] += max(len(la), len(lb))
        out["chunks_agree"] += sum(1 for x, y in zip(la, lb) if x == y)
        out["traces_identical_labels"] += int(la == lb)
        va, vb = r.get("verdicts", []), s.get("verdicts", [])
        out["raw_chunks"] += max(len(va), len(vb))
        out["raw_verdicts_agree"] += sum(1 for x, y in zip(va, vb) if x == y)
    out["chunk_agreement_rate"] = out["chunks_agree"] / out["chunks"] if out["chunks"] else None
    out["raw_verdict_agreement_rate"] = out["raw_verdicts_agree"] / out["raw_chunks"] if out["raw_chunks"] else None
    return out


def compare(first, rerun):
    diffs, compared = [], []
    ids_a = [r["id"] for r in first["scores"]]
    ids_b = [r["id"] for r in rerun["scores"]]
    compared.append("scores.jsonl id order")
    if ids_a != ids_b:
        diffs.append({"field": "scores.jsonl id order", "first_n": len(ids_a), "rerun_n": len(ids_b),
                      "only_first": sorted(set(ids_a) - set(ids_b))[:20], "only_rerun": sorted(set(ids_b) - set(ids_a))[:20]})
    by_b = {r["id"]: r for r in rerun["scores"]}
    agree = total = 0
    max_probe_diff = 0.0
    token_len_mismatch = []
    for r in first["scores"]:
        s = by_b.get(r["id"])
        if s is None:
            continue
        la, lb = r["labels"], s["labels"]
        total += max(len(la), len(lb))
        agree += sum(1 for x, y in zip(la, lb) if x == y)
        if r.get("token_lengths") != s.get("token_lengths"):
            token_len_mismatch.append(r["id"])
        if len(r.get("probe", [])) == len(s.get("probe", [])):
            for x, y in zip(r["probe"], s["probe"]):
                max_probe_diff = max(max_probe_diff, abs(x - y))
    labels_exact = ids_a == ids_b and agree == total
    compared.append("scores.jsonl labels (exact)")
    label_rate = agree / total if total else None
    if not labels_exact:
        diffs.append({"field": "scores.jsonl labels", "agreement_rate": label_rate, "chunks": total})
    compared.append("scores.jsonl token_lengths (exact)")
    if token_len_mismatch:
        diffs.append({"field": "scores.jsonl token_lengths", "ids": token_len_mismatch[:20], "n": len(token_len_mismatch)})

    split = None
    if first.get("labels") is not None or rerun.get("labels") is not None:
        fa, fb = first.get("labels") or [], rerun.get("labels") or []
        ia, ib = [r["id"] for r in fa], [r["id"] for r in fb]
        compared.append("labels.jsonl id order")
        if ia != ib:
            diffs.append({"field": "labels.jsonl id order", "first_n": len(ia), "rerun_n": len(ib)})
            labels_exact = False
        by_lb = {r["id"]: r for r in fb}
        bad = [r["id"] for r in fa if r["id"] in by_lb and r["labels"] != by_lb[r["id"]]["labels"]]
        compared.append("labels.jsonl labels (exact, every trace)")
        if bad:
            labels_exact = False
            diffs.append({"field": "labels.jsonl labels", "traces_differing": len(bad), "ids": bad[:20]})
        split = {name: label_split(fa, fb, lo, hi) for name, (lo, hi) in SPLITS.items()}

    names = sorted(set(first["analyses"]) | set(rerun["analyses"]))
    for name in names:
        a, b = first["analyses"].get(name), rerun["analyses"].get(name)
        if a is None or b is None:
            diffs.append({"field": name, "problem": "missing in " + ("first" if a is None else "rerun")})
            continue
        pa, pb = a["point"], b["point"]
        if labels_exact:
            for k in COUNT_FIELDS:
                compared.append(f"{name}:point.{k} (exact)")
                if pa.get(k) != pb.get(k):
                    diffs.append({"field": f"{name}:point.{k}", "first": pa.get(k), "rerun": pb.get(k)})
            for k in AUC_FIELDS:
                compared.append(f"{name}:point.{k} (within {AUC_TOL})")
                if abs(pa[k] - pb[k]) > AUC_TOL:
                    diffs.append({"field": f"{name}:point.{k}", "first": pa[k], "rerun": pb[k], "tolerance": AUC_TOL})
        else:
            da = pa["pooled_auc"] - pa["within_auc_pairs"]
            db = pb["pooled_auc"] - pb["within_auc_pairs"]
            compared.append(f"{name}:D (within {D_TOL_IF_LABELS_DIFFER}, labels differ)")
            if abs(da - db) > D_TOL_IF_LABELS_DIFFER:
                diffs.append({"field": f"{name}:D", "first": da, "rerun": db, "tolerance": D_TOL_IF_LABELS_DIFFER})
        for seed in sorted(set(a.get("bootstrap", {})) | set(b.get("bootstrap", {}))):
            ba, bb = a.get("bootstrap", {}).get(seed), b.get("bootstrap", {}).get(seed)
            if ba is None or bb is None:
                diffs.append({"field": f"{name}:bootstrap.{seed}", "problem": "missing in one run"})
                continue
            for metric in sorted(set(ba) | set(bb)):
                for bound in ("lo", "hi"):
                    path = f"{name}:bootstrap.{seed}.{metric}.{bound}"
                    compared.append(f"{path} (within {BOOT_TOL})")
                    x, y = ba.get(metric, {}).get(bound), bb.get(metric, {}).get(bound)
                    if x is None or y is None or abs(x - y) > BOOT_TOL:
                        diffs.append({"field": path, "first": x, "rerun": y, "tolerance": BOOT_TOL})
    info = {"label_agreement_rate": label_rate, "chunks_compared": total, "max_abs_probe_score_diff": max_probe_diff,
            "labels_exact": labels_exact}
    if split is not None:
        info["amendment_5_label_split"] = {"descriptive": True, "note": "AMENDMENT-5 added check; no interval, no rule", **split}
    return compared, diffs, info


def selftest(run_dir):
    base = load_run(run_dir)
    results = []
    _, d, _ = compare(base, copy.deepcopy(base))
    results.append(("identical copy matches", not d))

    def planted(fn):
        r = copy.deepcopy(base)
        fn(r)
        return bool(compare(base, r)[1])

    def flip(r):
        r["scores"][0]["labels"][0] = not r["scores"][0]["labels"][0]

    def auc(r):
        for a in r["analyses"].values():
            a["point"]["pooled_auc"] += 0.006

    def bound(r):
        for a in r["analyses"].values():
            a["bootstrap"]["0"]["pooled_auc"]["lo"] += 0.011

    def drop(r):
        r["scores"].pop()

    def reorder(r):
        r["scores"][0], r["scores"][1] = r["scores"][1], r["scores"][0]

    def noise(r):
        r["scores"][0]["probe"][0] += 1e-4
        for a in r["analyses"].values():
            a["point"]["pooled_auc"] += 0.004

    def flip_unscored(r):
        row = next((x for x in r["labels"] if not x["labels"]), r["labels"][0])
        row["labels"] = [not v for v in row["labels"]] or [True]

    if base.get("labels"):
        results.append(("labels.jsonl change rejected", planted(flip_unscored)))
    for name, fn in (("label flip rejected", flip), ("AUC shift 0.006 rejected", auc),
                     ("bootstrap bound shift 0.011 rejected", bound), ("dropped trace rejected", drop),
                     ("reordered traces rejected", reorder)):
        results.append((name, planted(fn)))
    results.append(("AUC noise 0.004 accepted", not planted(noise)))
    for name, ok in results:
        print(("ok   " if ok else "FAIL ") + name)
    return 0 if all(ok for _, ok in results) else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--first")
    ap.add_argument("--rerun")
    ap.add_argument("--out")
    ap.add_argument("--environment", default="")
    ap.add_argument("--command", action="append", default=[])
    ap.add_argument("--selftest")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest(a.selftest)
    if os.path.exists(a.out):
        print(f"refusing: {a.out} exists (a rerun record is never edited)")
        return 4
    for d in (a.first, a.rerun):
        if not os.path.exists(os.path.join(d, "scores.jsonl")):
            print(f"refusing: {d}/scores.jsonl missing; the run did not finish")
            return 5
    compared, diffs, info = compare(load_run(a.first), load_run(a.rerun))
    rec = {"label": "clean rerun", "environment": a.environment, "commands": a.command,
           "first_run": a.first, "rerun_dir": a.rerun, "compared": compared, "excluded_fields": EXCLUDED,
           "tolerances": {"labels": "exact", "pooled_and_within_auc": AUC_TOL, "bootstrap_bounds": BOOT_TOL,
                          "D_if_labels_differ": D_TOL_IF_LABELS_DIFFER},
           "info": info, "matched": not diffs, "differences": diffs}
    with open(a.out, "w") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"matched": rec["matched"], "differences": len(diffs), "compared": len(compared)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
