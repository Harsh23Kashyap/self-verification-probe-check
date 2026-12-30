"""Second implementation for the AMENDMENT-6 pad arm (endpoints A6-1 to A6-3), to run after the pad-arm chain ends.

python3 validate/validate_amendment6_pad.py                       (real run: refuses until results/pad-arm-1.run-record.json exists)
python3 validate/validate_amendment6_pad.py --phase mixed --out results/amendment-6-pad-mixed-validation.json
    (mixed phase only, A6-1: needs the extract-mixed and analyze-mixed receipts with exit 0; reads only the leading
     scores.jsonl lines that hold the 144 mixed traces, which is what analyze-mixed read, so a running rest phase
     appending later lines does not change the input)
python3 validate/validate_amendment6_pad.py --test-pad P --test-mixed M --out O   (self-test on a synthetic pad file; no evaluation score read)
python3 validate/validate_amendment6_pad.py --out results/amendment-7-pad-validation.json
    (whole arm: the sealed analyze-full step failed, so the whole-cohort report is AMENDMENT-7's
     results/pad-arm-1-a7/amendment-7-full.json; it is used when amendment-6-full.json is absent)

Phase checks on the whole arm: scores.jsonl holds the 144 mixed traces first, then the 354 rest-phase traces;
its first 158 lines (144 mixed plus the 14 rest traces written before the 11 Dec reboot) hash to the sha256 recorded
in results/pad-arm-1.resume.json, so the resume only appended; the rest lines are the scored non-mixed ids.
AMENDMENT-7 checks: the failed analyze-full receipt is kept with exit 1, the cohort ids absent from the pad arm are
exactly the cohort ids cohort-run-4 left unscored (so the sealed check could never pass), and the report's
completeness block equals these counts.

Recomputes from raw outputs (pad-arm scores.jsonl, cohort-run-4 scores.jsonl) and AMENDMENT-6.md:
- the released batch layout (10 slices of 50 trace lines, batches of 64 prompts in question then chunk order,
  left pads = longest prompt in the batch minus the prompt's length) and every chunk's pad count;
- pooled AUC, pair- and trace-weighted within-trace AUC and D for both arms, and pad minus current, paired
  (one resample for both arms), on the 144 mixed cohort traces and, when present, on the whole cohort;
- counts, then the reported points (exact, 1e-12) and stream-0 bounds (0.01, PROTOCOL.md's stream rule) with this
  validator's own resampling stream.
Arithmetic comes from validate/validate_amendment6.py (validator code); nothing from src/ or scripts/ is imported.
"""
import argparse
import copy
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_amendment6 as V  # noqa: E402  (validator arithmetic only)

PKG = V.PKG
RUN_DIR = "results/pad-arm-1"
RECORD = "results/pad-arm-1.run-record.json"
RESUME = "results/pad-arm-1.resume.json"
A7_DIR = "results/pad-arm-1-a7"
A7_REPORT = A7_DIR + "/amendment-7-full.json"
A7_RECORD = "results/pad-arm-1-a7.run-record.json"
MIXED_RECEIPTS = ["receipts/extract-mixed.json.gz", "receipts/analyze-mixed.json.gz"]
ARM_KEYS = ["pooled_auc", "within_auc_pairs", "within_auc_traces", "pooled_minus_within"]
DIFF_KEYS = ["pooled_auc", "within_auc_pairs", "pooled_minus_within"]


def layout_pads(token_lengths):
    pads = {}
    for f in range(0, 500, 50):
        prompts = [(i, k, n) for i in range(f, f + 50) if i in token_lengths for k, n in enumerate(token_lengths[i])]
        for b in range(0, len(prompts), 64):
            batch = prompts[b:b + 64]
            longest = max(n for _, _, n in batch)
            for i, k, n in batch:
                pads[(i, k)] = longest - n
    return pads


def paired_boot(tc, tp, n_boot, seed=6001, batch=500):
    assert tc["ids"] == tp["ids"] and np.array_equal(tc["y"], tp["y"])
    rng = np.random.default_rng(seed)
    T = len(tc["ids"])
    acc = {}
    done = 0
    while done < n_boot:
        b = min(batch, n_boot - done)
        idx = rng.integers(0, T, size=(b, T))
        C = np.zeros((b, T))
        np.add.at(C, (np.repeat(np.arange(b), T), idx.ravel()), 1.0)
        sc, sp = V.stats_for_counts(tc, C), V.stats_for_counts(tp, C)
        for k in ARM_KEYS:
            acc.setdefault(("pad", k), []).append(sp[k])
        for k in DIFF_KEYS:
            acc.setdefault(("diff", k), []).append(sp[k] - sc[k])
        done += b
    out = {}
    for key, v in acc.items():
        v = np.concatenate(v)
        v = v[np.isfinite(v)]
        lo, hi = np.percentile(v, [2.5, 97.5])
        out[key] = {"lo": float(lo), "hi": float(hi)}
    return out


def check_set(c, name, rep, cur_rows, pad_rows, ids, boot):
    tc, tp = V.trace_tables(cur_rows, ids), V.trace_tables(pad_rows, ids)
    c.equal(f"{name}: same traces and chunk labels in both arms", (tc["ids"], tc["y"].tolist()), (tp["ids"], tp["y"].tolist()))
    c.equal(f"{name}: set size", len(tc["ids"]), rep["set"]["traces"])
    pc, pp = V.point(tc), V.point(tp)
    for arm, p, t in (("current_arm", pc, tc), ("pad_arm", pp, tp)):
        for k, v in V.counts(t).items():
            c.equal(f"{name}: {arm} count {k}", v, rep[arm][k])
        for k in ARM_KEYS:
            c.close(f"{name}: {arm} point {k}", p[k], rep[arm][k]["point"])
    for k in DIFF_KEYS:
        c.close(f"{name}: pad minus current point {k}", pp[k] - pc[k], rep["pad_minus_current"][k]["point"])
        c.close(f"{name}: identity pad minus current equals the difference of reported points ({k})",
                rep["pad_minus_current"][k]["point"], rep["pad_arm"][k]["point"] - rep["current_arm"][k]["point"])
    if boot is not None:
        for (kind, k), b in boot.items():
            ci = (rep["pad_arm"] if kind == "pad" else rep["pad_minus_current"])[k]["ci"]["0"]
            c.close(f"{name}: bound lo {kind} {k}", b["lo"], ci["lo"], V.BOUND_TOL)
            c.close(f"{name}: bound hi {kind} {k}", b["hi"], ci["hi"], V.BOUND_TOL)
    for blk, keys in (("pad_arm", ARM_KEYS), ("pad_minus_current", DIFF_KEYS)):
        worst = max(abs(rep[blk][k]["ci"][s][e] - rep[blk][k]["ci"]["0"][e]) for k in keys for s in ("1", "2") for e in ("lo", "hi"))
        c.add(f"{name}: reported streams agree within 0.01 ({blk})", worst <= V.BOUND_TOL, f"largest gap {worst:.5f}")
    sel = [x for r in pad_rows if r["id"] in ids for x in r["pads"]]
    pads = rep.get("pad_arm_pads", {})
    c.equal(f"{name}: pad chunks", len(sel), pads.get("chunks"))
    c.equal(f"{name}: zero-pad chunks", sum(x == 0 for x in sel), pads.get("zero_pad_chunks"))
    c.close(f"{name}: median pad", float(np.median(sel)), pads.get("median_pad"))
    return tc, tp


def receipt_rc(path):
    import gzip
    with gzip.open(path) as f:
        return json.load(f)["returncode"]


def mixed_prefix(path, mixed):
    """The leading complete lines of scores.jsonl that hold the mixed traces, and the sha256 of exactly those bytes."""
    import hashlib
    rows, raw, seen = [], b"", set()
    with open(path, "rb") as f:
        for line in f:
            if not line.endswith(b"\n"):
                break
            r = json.loads(line)
            if r["id"] not in mixed:
                break
            rows.append(r)
            raw += line
            seen.add(r["id"])
            if seen == mixed:
                break
    return rows, hashlib.sha256(raw).hexdigest()


def run_checks(d, boots=None):
    c = V.Checks()
    cur, pad = d["cur"], d["pad"]
    cur_by = {r["id"]: r for r in cur}
    ids = [r["id"] for r in pad]
    c.equal("pad rows: ids unique", len(ids), len(set(ids)))
    c.add("pad rows: every id scored in cohort-run-4", set(ids) <= set(cur_by), f"{len(ids)} rows")
    bad = [r["id"] for r in pad if r["id"] in cur_by and (r["labels"] != cur_by[r["id"]]["labels"] or r["token_lengths"] != cur_by[r["id"]]["token_lengths"])]
    c.equal("pad rows: labels and token lengths equal cohort-run-4", bad, [])
    lay = layout_pads({r["id"]: r["token_lengths"] for r in cur})
    badpad = [r["id"] for r in pad if [lay[(r["id"], k)] for k in range(len(r["labels"]))] != r["pads"]]
    c.equal("pad rows: pad counts equal the released layout recomputed from token lengths", badpad, [])
    qo = [r["id"] for r in pad if r["id"] in cur_by and r["probe_question_only"] != cur_by[r["id"]]["probe_question_only"]]
    c.equal("pad rows: question-only score copied from cohort-run-4 (AMENDMENT-6, Method 3)", qo, [])
    pad_sorted = sorted(pad, key=lambda r: r["id"])
    cohort = set(range(500)) - V.DEV - V.SMOKE
    mixed = {r["id"] for r in cur if r["id"] in cohort and 0 < sum(map(bool, r["labels"])) < len(r["labels"])}
    c.equal("mixed set: 144 cohort traces", len(mixed), 144)
    c.add("mixed set: every mixed trace has a pad row", mixed <= set(ids), f"{len(mixed - set(ids))} missing")
    ph = d.get("phase")
    if ph is not None:
        order = [r["id"] for r in pad]
        c.equal("phases: the first 144 lines are the mixed traces", set(order[:len(mixed)]), mixed)
        rest = set(cur_by) - mixed
        c.equal("phases: the remaining lines are the scored non-mixed traces", set(order[len(mixed):]), rest)
        c.equal("phases: rest-phase line count", len(order) - len(mixed), ph["rest_total"])
        c.equal("phases: rest ids written before the reboot", order[len(mixed):ph["prefix_lines"]], ph["rest_before"])
        c.equal("phases: sha256 of the first lines equals results/pad-arm-1.resume.json", ph["prefix_sha"], ph["prefix_sha_recorded"])
        c.equal("phases: the rest ids appear in ascending order", order[len(mixed):], sorted(order[len(mixed):]))
    comp = (d.get("full_rep") or {}).get("completeness")
    if comp is not None:
        unscored = sorted(cohort - set(cur_by))
        c.equal("AMENDMENT-7: cohort ids absent from the pad arm equal the cohort ids cohort-run-4 left unscored",
                sorted(cohort - set(ids)), unscored)
        c.equal("AMENDMENT-7: completeness cohort_ids", comp["cohort_ids"], len(cohort))
        c.equal("AMENDMENT-7: completeness cohort_scored_in_cohort_run_4", comp["cohort_scored_in_cohort_run_4"], len(cohort & set(cur_by)))
        c.equal("AMENDMENT-7: completeness cohort_unscored", comp["cohort_unscored"], unscored)
        c.equal("AMENDMENT-7: completeness pad_arm_traces", comp["pad_arm_traces"], len(ids))
        c.equal("AMENDMENT-7: completeness pad_arm_cohort_traces", comp["pad_arm_cohort_traces"], len(cohort & set(ids)))
        c.equal("AMENDMENT-7: report names its amendment and the source of its endpoints",
                (d["full_rep"].get("amendment"), d["full_rep"].get("endpoints_of")), ("AMENDMENT-7.md", "AMENDMENT-6.md"))
        c.equal("AMENDMENT-7: report set size equals the scored cohort", d["full_rep"]["set"]["traces"], len(cohort & set(cur_by)))
        for blk in ("current_arm", "pad_arm"):
            c.equal(f"AMENDMENT-7: {blk} chunk count equals pad chunks", d["full_rep"][blk]["n_chunks"], d["full_rep"]["pad_arm_pads"]["chunks"])
        rr = d["full_rep"].get("rule_relabel", {})
        src_ = rr.get("rule_sources", {})
        c.equal("rule relabel: no_result plus math_verify equals the cohort chunks", src_.get("no_result", 0) + src_.get("math_verify", 0), d["full_rep"]["pad_arm"]["n_chunks"])
        c.equal("rule relabel: labelled chunks equal the math_verify count", rr.get("chunks_with_rule_label"), src_.get("math_verify"))
    for name, rc in (d.get("receipts") or {}).items():
        c.equal(f"receipt {name} returncode", rc[0], rc[1])
    if d.get("mixed_rep") is not None:
        check_set(c, "mixed", d["mixed_rep"], cur, pad_sorted, mixed, (boots or {}).get("mixed"))
    if d.get("full_rep") is not None:
        check_set(c, "cohort", d["full_rep"], cur, pad_sorted, cohort, (boots or {}).get("cohort"))
    for name, an in (d.get("sealed_analyses") or {}).items():
        sub = cohort if name == "analysis-cohort.json" else set(range(500))
        p = V.point(V.trace_tables(pad_sorted, sub))
        for k in ("pooled_auc", "within_auc_pairs", "within_auc_traces"):
            c.close(f"pad arm {name} point {k}", p[k], an["point"][k])
    return c.items


def c_pad_score(d):
    r = next(r for r in d["pad"] if 0 < sum(r["labels"]) < len(r["labels"]))
    r["probe"][r["labels"].index(False)] = 0.999999


def c_pad_reorder_within(d):
    r = next(r for r in d["pad"] if 0 < sum(r["labels"]) < len(r["labels"]) and r["probe"][r["labels"].index(True)] != r["probe"][r["labels"].index(False)])
    i, j = r["labels"].index(True), r["labels"].index(False)
    r["probe"][i], r["probe"][j] = r["probe"][j], r["probe"][i]


def c_pad_drop(d):
    d["pad"] = d["pad"][1:]


def c_pad_label_flip(d):
    d["pad"][0]["labels"][0] = not d["pad"][0]["labels"][0]


def c_pad_count(d):
    d["pad"][0]["pads"][0] += 1


def c_phase_reorder(d):
    d["pad"] = d["pad"][-1:] + d["pad"][:-1]


def c_full_point(d):
    d["full_rep"]["pad_arm"]["pooled_auc"]["point"] += 0.001


def c_completeness(d):
    d["full_rep"]["completeness"]["cohort_unscored"] = d["full_rep"]["completeness"]["cohort_unscored"][:1]


def c_report_point(d):
    d["mixed_rep"]["pad_arm"]["within_auc_pairs"]["point"] += 0.001


CORRUPTIONS = [("pad score change on one wrong chunk", c_pad_score), ("reorder a right and a wrong pad score inside one trace", c_pad_reorder_within),
               ("membership: one pad row dropped", c_pad_drop), ("label flip in one pad row", c_pad_label_flip),
               ("pad count off by one", c_pad_count), ("reported pad within-trace point moved by 0.001", c_report_point)]
FULL_CORRUPTIONS = [("reorder: last rest-phase line moved to the front", c_phase_reorder),
                    ("whole-cohort pad pooled point moved by 0.001", c_full_point),
                    ("completeness block drops an unscored cohort id", c_completeness)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--test-pad")
    ap.add_argument("--test-mixed")
    ap.add_argument("--out", default="results/amendment-6-pad-validation.json")
    ap.add_argument("--phase", choices=["mixed", "full"], default="full")
    a = ap.parse_args()
    t0 = time.time()
    test = bool(a.test_pad)
    phase_mixed = a.phase == "mixed" and not test
    if phase_mixed:
        bad = [r for r in MIXED_RECEIPTS if not os.path.isfile(os.path.join(PKG, RUN_DIR, r)) or receipt_rc(os.path.join(PKG, RUN_DIR, r)) != 0]
        if bad:
            sys.exit(f"refusing: mixed-phase receipts missing or not exit 0: {bad}")
    elif not test and not os.path.exists(os.path.join(PKG, RECORD)):
        sys.exit(f"refusing: {RECORD} does not exist, so the pad-arm chain has not ended; no pad score is read before then")
    cur = V.read_jsonl(os.path.join(PKG, V.RUN, "scores.jsonl"))
    pad_path = a.test_pad or os.path.join(PKG, RUN_DIR, "scores.jsonl")
    cohort0 = set(range(500)) - V.DEV - V.SMOKE
    mixed0 = {r["id"] for r in cur if r["id"] in cohort0 and 0 < sum(map(bool, r["labels"])) < len(r["labels"])}
    prefix_sha = None
    if phase_mixed:
        pad, prefix_sha = mixed_prefix(pad_path, mixed0)
    else:
        pad = V.read_jsonl(pad_path)
    mixed_path = a.test_mixed or os.path.join(PKG, RUN_DIR, "amendment-6-mixed.json")
    full_path = None if (test or phase_mixed) else os.path.join(PKG, RUN_DIR, "amendment-6-full.json")
    receipts, phase = {}, None
    if full_path and not os.path.exists(full_path):
        a7 = os.path.join(PKG, A7_REPORT)
        if not os.path.exists(os.path.join(PKG, A7_RECORD)) or not os.path.exists(a7):
            sys.exit(f"refusing: {RUN_DIR}/amendment-6-full.json and {A7_REPORT} with {A7_RECORD} are both absent")
        full_path = a7
        for n, want in (("extract-mixed", 0), ("analyze-mixed", 0), ("extract-rest", 0), ("analyze-all", 0), ("analyze-cohort", 0), ("analyze-full", 1)):
            receipts[f"{RUN_DIR}/{n}"] = (receipt_rc(os.path.join(PKG, RUN_DIR, "receipts", f"{n}.json.gz")), want)
        receipts[f"{A7_DIR}/analyze-full"] = (receipt_rc(os.path.join(PKG, A7_DIR, "receipts", "analyze-full.json.gz")), 0)
        receipts[A7_RECORD + " exit_code"] = (json.load(open(os.path.join(PKG, A7_RECORD)))["exit_code"], 0)
    if not test and not phase_mixed:
        import hashlib
        res = json.load(open(os.path.join(PKG, RESUME)))
        with open(pad_path, "rb") as f:
            head = b"".join(f.readline() for _ in range(res["scores_lines"]))
        phase = {"prefix_lines": res["scores_lines"], "prefix_sha": hashlib.sha256(head).hexdigest(),
                 "prefix_sha_recorded": res["sha256"]["results/pad-arm-1/scores.jsonl"],
                 "rest_before": res["rest_ids_already_scored"], "rest_total": res["rest_traces_total"]}
    d = {"cur": cur, "pad": pad, "mixed_rep": json.load(open(mixed_path)), "phase": phase, "receipts": receipts,
         "full_rep": json.load(open(full_path)) if full_path and os.path.exists(full_path) else None,
         "sealed_analyses": {} if (test or phase_mixed) else {n: json.load(open(os.path.join(PKG, RUN_DIR, n)))
                                             for n in ("analysis-cohort.json", "analysis-all.json") if os.path.exists(os.path.join(PKG, RUN_DIR, n))}}
    pad_sorted = sorted(pad, key=lambda r: r["id"])
    cohort = set(range(500)) - V.DEV - V.SMOKE
    mixed = {r["id"] for r in cur if r["id"] in cohort and 0 < sum(map(bool, r["labels"])) < len(r["labels"])}
    boots = {"mixed": paired_boot(V.trace_tables(cur, mixed), V.trace_tables(pad_sorted, mixed), a.n_boot)}
    if d["full_rep"] is not None:
        boots["cohort"] = paired_boot(V.trace_tables(cur, cohort), V.trace_tables(pad_sorted, cohort), a.n_boot)
    checks = run_checks(d, boots)
    tests = []
    for name, fn in CORRUPTIONS + (FULL_CORRUPTIONS if d["full_rep"] is not None and phase is not None else []):
        dd = copy.deepcopy(d)
        fn(dd)
        failed = [i["name"] for i in run_checks(dd) if not i["ok"]]
        tests.append({"name": name, "rejected": bool(failed), "failed_checks": failed[:6]})
    passed = all(i["ok"] for i in checks) and all(t["rejected"] for t in tests)
    inputs = {os.path.relpath(p, PKG): V.sha256(p) for p in [os.path.join(PKG, V.RUN, "scores.jsonl"), mixed_path] + ([] if phase_mixed else [pad_path]) + ([full_path] if d["full_rep"] else [])}
    if phase_mixed:
        inputs[os.path.relpath(pad_path, PKG) + f" (first {len(pad)} lines)"] = prefix_sha
    mode = "self-test on synthetic pad scores" if test else ("pad-arm-1, mixed phase (A6-1)" if phase_mixed else
                                                             "pad-arm-1, whole arm (A6-1 to A6-3; whole-cohort report " + os.path.relpath(full_path, PKG) + ")")
    rec = {"validator": "validate/validate_amendment6_pad.py", "label": "separately implemented local validation (second implementation)",
           "mode": mode, "inputs": inputs, "passed": passed, "n_boot": a.n_boot,
           "resampling_stream": "numpy default_rng(6001)", "checks": checks, "corruption_tests": tests,
           "recomputed": {"bootstrap_second_stream": {f"{s}:{k[0]}:{k[1]}": v for s, b in boots.items() for k, v in b.items()}},
           "seconds": round(time.time() - t0, 1)}
    out = a.out if os.path.isabs(a.out) else os.path.join(PKG, a.out)
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    print(json.dumps({"passed": passed, "checks": f"{sum(i['ok'] for i in checks)} of {len(checks)}",
                      "corruptions_rejected": f"{sum(t['rejected'] for t in tests)} of {len(tests)}", "seconds": rec["seconds"]}))
    for i in checks:
        if not i["ok"]:
            print("FAIL", i["name"], i["detail"])
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
