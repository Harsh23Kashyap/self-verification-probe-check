"""Second implementation for AMENDMENT-6: recompute every number of results/amendment-6-extras.json from raw outputs.

python3 validate/validate_amendment6.py [--n-boot 10000] [--extras results/amendment-6-extras.json] [--out results/amendment-6-validation.json]

Inputs: results/cohort-run-4/scores.jsonl and labels.jsonl (raw outputs), PROTOCOL.md (cohort rule, metric
definitions, bootstrap rule) and AMENDMENT-6.md (endpoint list). Imports nothing from src/ or scripts/: the AUC,
within-trace AUC and cluster bootstrap below are written from the protocol text (ties count one half; within-trace
pairs only inside one resampled copy; problem-cluster percentile bootstrap, 10,000 resamples).

The bootstrap here uses its own resampling stream (numpy default_rng(6000)), so its bounds are compared with the
producer's stream 0 under the protocol's 0.01 agreement rule; point values and counts must match to 1e-12.

The pad arm (results/pad-arm-1) is checked for structure only until its run record exists: no pad-arm probe score
is read before then, so no partial outcome is seen.
"""
import argparse
import copy
import hashlib
import json
import os
import sys
import time

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = "results/cohort-run-4"
DEV = {22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367}  # PROTOCOL.md, Evaluation cohort
SMOKE = {10, 21}
EXACT = 1e-12
BOUND_TOL = 0.01  # PROTOCOL.md: resampling streams must agree within 0.01 on each bound
SEALED = "results/freeze-amendment-6.json"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


# Metric arithmetic, from PROTOCOL.md (Primary endpoint).

def weighted_auc(scores, labels, W):
    """Pooled ROC-AUC for each row of chunk weights W (B x n); ties count one half."""
    order = np.argsort(scores, kind="mergesort")
    s, y, W = scores[order], labels[order].astype(float), W[:, order]
    # tie groups in sorted order
    new = np.r_[True, s[1:] != s[:-1]]
    gid = np.cumsum(new) - 1
    starts = np.flatnonzero(new)
    ends = np.r_[starts[1:], len(s)] - 1
    P, N = W * y, W * (1.0 - y)
    Cn = np.cumsum(N, axis=1)
    Cn0 = np.concatenate([np.zeros((W.shape[0], 1)), Cn], axis=1)  # Cn0[:, k] = negatives before k
    below = Cn0[:, starts[gid]]
    ingroup = Cn0[:, ends[gid] + 1] - below
    num = (P * (below + 0.5 * ingroup)).sum(axis=1)
    return num / (P.sum(axis=1) * N.sum(axis=1))


def trace_tables(rows, ids, field="probe"):
    """Per-trace arrays: chunk scores, labels, wins and pairs inside the trace."""
    T = [r for r in rows if r["id"] in ids]
    s, y, owner, qo, tm = [], [], [], [], []
    wins, pairs, n_chunks, n_pos = [], [], [], []
    for t, r in enumerate(T):
        lab = [bool(v) for v in r["labels"]]
        sc = [float(v) for v in r[field]]
        assert len(lab) == len(sc)
        s += sc
        y += lab
        owner += [t] * len(lab)
        qo += [float(r["probe_question_only"])] * len(lab)
        tm += [float(np.mean(sc))] * len(lab)
        pos = [a for a, b in zip(sc, lab) if b]
        neg = [a for a, b in zip(sc, lab) if not b]
        w = sum((1.0 if p > q else 0.5 if p == q else 0.0) for p in pos for q in neg)
        wins.append(w)
        pairs.append(len(pos) * len(neg))
        n_chunks.append(len(lab))
        n_pos.append(len(pos))
    return {"ids": [r["id"] for r in T], "s": np.array(s), "y": np.array(y, bool), "owner": np.array(owner),
            "q": np.array(qo), "tm": np.array(tm), "wins": np.array(wins), "pairs": np.array(pairs, float),
            "n": np.array(n_chunks, float), "npos": np.array(n_pos, float)}


def mv(C, v):
    """Row sums of C * v without BLAS (numpy's Accelerate matmul raises spurious float warnings on this laptop)."""
    return (C * v).sum(axis=1)


def stats_for_counts(t, C):
    """Every statistic for trace multiplicities C (B x T). Within-trace pairs never cross copies."""
    W = C[:, t["owner"]]
    pooled = weighted_auc(t["s"], t["y"], W)
    out = {"pooled_auc": pooled,
           "question_only_pooled_auc": weighted_auc(t["q"], t["y"], W),
           "trace_mean_pooled_auc": weighted_auc(t["tm"], t["y"], W),
           "positive_rate": mv(C, t["npos"]) / mv(C, t["n"])}
    out["trace_mean_minus_probe_pooled_auc"] = out["trace_mean_pooled_auc"] - pooled
    with np.errstate(invalid="ignore", divide="ignore"):
        within = mv(C, t["wins"]) / mv(C, t["pairs"])
        m = t["pairs"] > 0
        per = np.where(m, t["wins"] / np.where(m, t["pairs"], 1), 0.0)
        within_tr = mv(C[:, m], per[m]) / C[:, m].sum(axis=1)
    out["within_auc_pairs"] = within
    out["within_auc_traces"] = within_tr
    out["pooled_minus_within"] = pooled - within
    return out


def point(t):
    return {k: float(v[0]) for k, v in stats_for_counts(t, np.ones((1, len(t["ids"])))).items()}


def bootstrap(t, n_boot, seed=6000, batch=500):
    rng = np.random.default_rng(seed)
    T = len(t["ids"])
    acc = {}
    done = 0
    while done < n_boot:
        b = min(batch, n_boot - done)
        idx = rng.integers(0, T, size=(b, T))
        C = np.zeros((b, T))
        np.add.at(C, (np.repeat(np.arange(b), T), idx.ravel()), 1.0)
        for k, v in stats_for_counts(t, C).items():
            acc.setdefault(k, []).append(v)
        done += b
    out = {}
    for k, v in acc.items():
        v = np.concatenate(v)
        v = v[np.isfinite(v)]
        lo, hi = np.percentile(v, [2.5, 97.5])
        out[k] = {"lo": float(lo), "hi": float(hi), "finite": int(len(v))}
    return out


def counts(t):
    n_pos = float(t["npos"].sum())
    n = float(t["n"].sum())
    return {"n_traces": len(t["ids"]), "n_chunks": int(n), "traces_with_both_classes": int((t["pairs"] > 0).sum()),
            "within_pairs": int(t["pairs"].sum()), "all_pairs": int(n_pos * (n - n_pos))}


# Checks.

class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, ok, detail=""):
        self.items.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    def close(self, name, got, want, tol=EXACT):
        ok = want is not None and got is not None and abs(float(got) - float(want)) <= tol
        self.add(name, ok, f"recomputed {got!r}, reported {want!r}, tolerance {tol}")

    def equal(self, name, got, want):
        self.add(name, got == want, f"recomputed {got!r}, reported {want!r}")


def load(pkg):
    scores = read_jsonl(os.path.join(pkg, RUN, "scores.jsonl"))
    labels = read_jsonl(os.path.join(pkg, RUN, "labels.jsonl"))
    extras = json.load(open(os.path.join(pkg, "results", "amendment-6-extras.json")))
    cohort_analysis = json.load(open(os.path.join(pkg, RUN, "analysis-cohort.json")))
    prior = json.load(open(os.path.join(pkg, "results", "cohort-run-4-validation.json")))
    return {"scores": scores, "labels": labels, "extras": extras, "cohort_analysis": cohort_analysis, "prior": prior,
            "cohort": set(range(500)) - DEV - SMOKE}


def run_checks(d, boot=None, check_files=True):
    c = Checks()
    sc, lab, ex = d["scores"], d["labels"], d["extras"]
    ids = [r["id"] for r in sc]
    # splits and identities of the raw files
    c.equal("scores.jsonl ids strictly increasing and unique", ids == sorted(set(ids)), True)
    c.add("scores.jsonl ids inside 0..499", all(0 <= i < 500 for i in ids), f"{len(ids)} rows")
    lab_by = {int(r["id"]): r for r in lab}
    c.equal("labels.jsonl covers 500 traces", len(lab_by), 500)
    mism = [r["id"] for r in sc if [bool(x) for x in lab_by[r["id"]]["labels"]] != [bool(x) for x in r["labels"]]]
    c.equal("labels in scores.jsonl equal labels.jsonl for every scored trace", mism, [])
    no_chunk = sorted(set(range(500)) - set(ids))
    c.add("traces absent from scores.jsonl have no labeled chunk", all(not lab_by[i]["labels"] for i in no_chunk), no_chunk)
    c.equal("cohort rule: 500 minus 12 dev minus 2 smoke", len(d["cohort"]), 486)
    c.equal("no dev or smoke trace in the cohort", sorted(d["cohort"] & (DEV | SMOKE)), [])
    mixed_ids = {r["id"] for r in sc if r["id"] in d["cohort"] and 0 < sum(map(bool, r["labels"])) < len(r["labels"])}
    tc = trace_tables(sc, d["cohort"])
    tm = trace_tables(sc, mixed_ids)
    t500 = trace_tables(sc, set(ids))
    c.equal("scored cohort traces (486 minus 2 with no labeled chunk)", len(tc["ids"]), 484)
    # counts
    cc, cm = counts(tc), counts(tm)
    for k, v in cc.items():
        c.equal(f"cohort count {k}", v, ex["current_arm_cohort"][k])
        if k in d["cohort_analysis"]["point"]:
            c.equal(f"cohort count {k} vs analysis-cohort.json", v, d["cohort_analysis"]["point"][k])
    for k, v in cm.items():
        c.equal(f"mixed-trace count {k}", v, ex["current_arm_mixed_traces"][k])
    c.equal("mixed-trace chunks equal AMENDMENT-6 text (1,493)", cm["n_chunks"], 1493)
    c.equal("every mixed trace has both classes", cm["traces_with_both_classes"], cm["n_traces"])
    # points
    pc, pm, p5 = point(tc), point(tm), point(t500)
    arm_keys = ["pooled_auc", "within_auc_pairs", "within_auc_traces", "pooled_minus_within"]
    for k in arm_keys:
        c.close(f"cohort point {k}", pc[k], ex["current_arm_cohort"][k]["point"])
        c.close(f"mixed-trace point {k}", pm[k], ex["current_arm_mixed_traces"][k]["point"])
    c.close("cohort positive rate", pc["positive_rate"], ex["current_arm_cohort"]["positive_rate"])
    c.close("mixed-trace positive rate", pm["positive_rate"], ex["current_arm_mixed_traces"]["positive_rate"])
    for k in ["question_only_pooled_auc", "trace_mean_pooled_auc", "trace_mean_minus_probe_pooled_auc", "positive_rate"]:
        c.close(f"cohort control {k}", pc[k], ex["current_arm_cohort_controls"][k]["point"])
    c.close("all-500 positive rate", p5["positive_rate"], ex["current_arm_all_500_positive_rate"]["point"])
    ca = d["cohort_analysis"]["point"]
    for mine, theirs in [("pooled_auc", "pooled_auc"), ("within_auc_pairs", "within_auc_pairs"),
                         ("within_auc_traces", "within_auc_traces"), ("question_only_pooled_auc", "question_only_probe_pooled_auc"),
                         ("trace_mean_pooled_auc", "trace_mean_probe_pooled_auc"), ("positive_rate", "positive_rate")]:
        c.close(f"{mine} vs analysis-cohort.json", pc[mine], ca[theirs])
    # identities
    c.close("identity: D = pooled minus within (reported)", ex["current_arm_cohort"]["pooled_minus_within"]["point"],
            ex["current_arm_cohort"]["pooled_auc"]["point"] - ex["current_arm_cohort"]["within_auc_pairs"]["point"])
    c.close("identity: trace-mean minus probe (reported)", ex["current_arm_cohort_controls"]["trace_mean_minus_probe_pooled_auc"]["point"],
            ex["current_arm_cohort_controls"]["trace_mean_pooled_auc"]["point"] - ex["current_arm_cohort"]["pooled_auc"]["point"])
    c.close("identity: within-trace AUC of the mixed set equals the cohort's (single-class traces have no pair)",
            ex["current_arm_mixed_traces"]["within_auc_pairs"]["point"], ex["current_arm_cohort"]["within_auc_pairs"]["point"])
    c.close("identity: trace-mean score ranks no pair inside a trace (within AUC 0.5)",
            float(trace_tables([{**r, "probe": [float(np.mean(r["probe"]))] * len(r["probe"])} for r in sc], mixed_ids)["wins"].sum()
                  / max(cm["within_pairs"], 1)), 0.5)
    rr = ex["rule_relabel"]
    c.equal("rule relabel: sources sum to the cohort chunk count", sum(rr["rule_sources"].values()), cc["n_chunks"])
    c.equal("rule relabel: labeled chunks equal the math_verify source count", rr["chunks_with_rule_label"], rr["rule_sources"].get("math_verify"))
    c.equal("rule relabel: floor flag follows PROTOCOL.md (60 traces, 500 pairs)", rr["current"]["floor_met"],
            rr["current"]["traces_with_both_classes"] >= 60 and rr["current"]["within_pairs"] >= 500)
    # producer's streams agree (protocol rule) and our stream agrees with stream 0
    blocks = {"current_arm_cohort": arm_keys, "current_arm_mixed_traces": arm_keys,
              "current_arm_cohort_controls": ["question_only_pooled_auc", "trace_mean_pooled_auc", "trace_mean_minus_probe_pooled_auc", "positive_rate"]}
    worst = 0.0
    for blk, keys in blocks.items():
        for k in keys:
            ci = ex[blk][k]["ci"]
            for st in ("1", "2"):
                worst = max(worst, abs(ci[st]["lo"] - ci["0"]["lo"]), abs(ci[st]["hi"] - ci["0"]["hi"]))
    c.add("reported streams 1 and 2 agree with stream 0 within 0.01 on every bound", worst <= BOUND_TOL, f"largest gap {worst:.5f}")
    c.equal("reported n_boot is 10,000 on streams 0, 1, 2", (ex["n_boot"], ex["streams"]), (10000, [0, 1, 2]))
    if boot is not None:
        for blk, src in [("current_arm_cohort", "cohort"), ("current_arm_mixed_traces", "mixed"), ("current_arm_cohort_controls", "cohort")]:
            for k in blocks[blk]:
                mine, ci = boot[src][k], ex[blk][k]["ci"]["0"]
                c.close(f"bound lo {blk}.{k} (second stream vs stream 0)", mine["lo"], ci["lo"], BOUND_TOL)
                c.close(f"bound hi {blk}.{k} (second stream vs stream 0)", mine["hi"], ci["hi"], BOUND_TOL)
        ci = ex["current_arm_all_500_positive_rate"]["ci"]["0"]
        c.close("bound lo all-500 positive rate", boot["all"]["positive_rate"]["lo"], ci["lo"], BOUND_TOL)
        c.close("bound hi all-500 positive rate", boot["all"]["positive_rate"]["hi"], ci["hi"], BOUND_TOL)
    if check_files:
        for rel in ("results/cohort-run-4/scores.jsonl", "results/cohort-run-4/labels.jsonl", "results/cohort-run-4/analysis-cohort.json"):
            c.equal(f"hash of {rel} unchanged since the passing cohort-run-4 validation", sha256(os.path.join(PKG, rel)), d["prior"]["inputs"].get(rel))
        c.equal("cohort-run-4 validation record passed", d["prior"].get("passed"), True)
        seal = json.load(open(os.path.join(PKG, SEALED)))
        bad = [f for f, h in seal["files"].items() if sha256(os.path.join(PKG, f)) != h]
        c.equal("AMENDMENT-6 seal: every sealed file hashes as sealed", bad, [])
    c.items += pad_structure(d)
    return c.items


def pad_structure(d):
    """Pad arm: structure only (ids, labels, token lengths, batch layout fields), never the probe scores, until it ends."""
    out = []
    path = os.path.join(PKG, "results", "pad-arm-1", "scores.jsonl")
    if not os.path.exists(path):
        return [{"name": "pad arm scores present", "ok": True, "detail": "absent; nothing to check"}]
    cur = {r["id"]: r for r in d["scores"]}
    rows = []
    with open(path) as f:
        for line in f:
            # a line still being written by a running rest phase has no newline yet and is skipped
            if line.strip() and line.endswith("\n"):
                r = json.loads(line)
                rows.append({k: r[k] for k in ("id", "labels", "token_lengths", "pads") if k in r})
    ids = [r["id"] for r in rows]
    mixed = {i for i, r in cur.items() if i in d["cohort"] and 0 < sum(map(bool, r["labels"])) < len(r["labels"])}
    # the mixed phase writes the 144 mixed cohort traces first; the rest phase then appends the other labeled traces
    head, tail = ids[:len(mixed)], ids[len(mixed):]
    order_ok = (set(head) <= mixed) and (len(head) < len(mixed) and not tail or set(head) == mixed) and set(tail).isdisjoint(mixed) and set(tail) <= set(cur)
    out.append({"name": "pad arm (partial): ids unique, the 144 mixed cohort traces first, then only other scored traces",
                "ok": len(ids) == len(set(ids)) and order_ok, "detail": f"{len(head)} of {len(mixed)} mixed and {len(tail)} other traces written"})
    bad = [r["id"] for r in rows if r["labels"] != cur[r["id"]]["labels"] or r["token_lengths"] != cur[r["id"]]["token_lengths"]]
    out.append({"name": "pad arm (partial): labels and token lengths equal cohort-run-4", "ok": not bad, "detail": f"mismatched ids {bad}"})
    badpad = [r["id"] for r in rows if "pads" in r and (len(r["pads"]) != len(r["labels"]) or any(p < 0 for p in r["pads"]))]
    out.append({"name": "pad arm (partial): one non-negative pad count per chunk", "ok": not badpad, "detail": f"bad ids {badpad}"})
    return out


# Planted corruptions.

def _mixed_row(d):
    return next(r for r in d["scores"] if r["id"] in d["cohort"] and 0 < sum(map(bool, r["labels"])) < len(r["labels"]))


def c_reorder_rows(d):
    s = d["scores"]
    s[3], s[4] = s[4], s[3]


def c_reorder_scores_within_trace(d):
    r = _mixed_row(d)
    i = r["labels"].index(True)
    j = r["labels"].index(False)
    r["probe"][i], r["probe"][j] = r["probe"][j], r["probe"][i]


def c_score_change(d):
    r = _mixed_row(d)
    j = r["labels"].index(False)
    r["probe"][j] = 0.999999


def c_question_only_change(d):
    d["scores"][5]["probe_question_only"] = 0.01


def c_membership_add_dev(d):
    d["cohort"] = d["cohort"] | {22}


def c_membership_drop(d):
    d["cohort"] = d["cohort"] - {_mixed_row(d)["id"]}


def c_label_flip(d):
    r = _mixed_row(d)
    r["labels"][0] = not r["labels"][0]
    lr = next(x for x in d["labels"] if int(x["id"]) == r["id"])
    lr["labels"][0] = not lr["labels"][0]


def c_label_flip_one_file(d):
    r = d["scores"][1]
    r["labels"][0] = not r["labels"][0]


def c_extras_point(d):
    d["extras"]["current_arm_cohort_controls"]["question_only_pooled_auc"]["point"] += 0.001


def c_extras_count(d):
    d["extras"]["current_arm_mixed_traces"]["within_pairs"] += 1


def c_extras_bound(d):
    d["extras"]["current_arm_cohort"]["within_auc_traces"]["ci"]["0"]["lo"] -= 0.03


def c_extras_stream(d):
    d["extras"]["current_arm_mixed_traces"]["pooled_auc"]["ci"]["2"]["hi"] += 0.02


CORRUPTIONS = [("reorder two trace rows", c_reorder_rows, False),
               ("reorder scores of a right and a wrong chunk inside one trace", c_reorder_scores_within_trace, False),
               ("score change on one wrong chunk", c_score_change, False),
               ("question-only score change", c_question_only_change, False),
               ("membership: dev trace 22 added to the cohort", c_membership_add_dev, False),
               ("membership: one mixed cohort trace dropped", c_membership_drop, False),
               ("label flip in both files", c_label_flip, False),
               ("label flip in scores.jsonl only", c_label_flip_one_file, False),
               ("reported control point moved by 0.001", c_extras_point, False),
               ("reported within-pair count off by one", c_extras_count, False),
               ("reported bound moved by 0.03", c_extras_bound, True),
               ("reported stream-2 bound moved by 0.02", c_extras_stream, False)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--extras", default="results/amendment-6-extras.json")
    ap.add_argument("--out", default="results/amendment-6-validation.json")
    a = ap.parse_args()
    t0 = time.time()
    d = load(PKG)
    if a.extras != "results/amendment-6-extras.json":
        d["extras"] = json.load(open(os.path.join(PKG, a.extras)))
    sc = d["scores"]
    mixed_ids = {r["id"] for r in sc if r["id"] in d["cohort"] and 0 < sum(map(bool, r["labels"])) < len(r["labels"])}
    boot = {"cohort": bootstrap(trace_tables(sc, d["cohort"]), a.n_boot),
            "mixed": bootstrap(trace_tables(sc, mixed_ids), a.n_boot),
            "all": bootstrap(trace_tables(sc, {r["id"] for r in sc}), a.n_boot)}
    checks = run_checks(d, boot)
    tests = []
    for name, fn, needs_boot in CORRUPTIONS:
        dd = copy.deepcopy(d)
        fn(dd)
        items = run_checks(dd, boot if needs_boot else None, check_files=False)
        failed = [i["name"] for i in items if not i["ok"]]
        tests.append({"name": name, "rejected": bool(failed), "failed_checks": failed[:6]})
    passed = all(i["ok"] for i in checks) and all(t["rejected"] for t in tests)
    tc = trace_tables(sc, d["cohort"])
    pc = point(tc)
    inputs = {rel: sha256(os.path.join(PKG, rel)) for rel in (f"{RUN}/scores.jsonl", f"{RUN}/labels.jsonl", f"{RUN}/analysis-cohort.json",
                                                               a.extras, "PROTOCOL.md", "AMENDMENT-6.md", SEALED)}
    rec = {"validator": "validate/validate_amendment6.py", "label": "separately implemented local validation (second implementation)",
           "scope": "AMENDMENT-6 extras phase (controls with intervals, mixed-trace pooled AUC and D, positive rates, rule-relabel counts); "
                    "pad arm structure on the traces written so far. The pad arm's endpoints A6-1 to A6-3 are not validated here: "
                    "the run is still in its mixed phase and no pad-arm score is read before its run record exists.",
           "inputs": inputs, "passed": passed, "n_boot": a.n_boot, "resampling_stream": "numpy default_rng(6000), not one of the producer's streams 0 to 2",
           "checks": checks, "corruption_tests": tests,
           "recomputed": {"primary_endpoint_D_cohort": pc["pooled_minus_within"], "within_auc_pairs_cohort": pc["within_auc_pairs"],
                          "point_cohort": pc, "point_mixed": point(trace_tables(sc, mixed_ids)),
                          "bootstrap_second_stream": boot},
           "not_recomputed": ["rule relabel labels and agreement 0.886: need a second implementation of the boxed or 'answer is' rule with math-verify; "
                              "only its count identities are checked",
                              "pad arm A6-1 to A6-3: run not finished"],
           "seconds": round(time.time() - t0, 1)}
    out = os.path.join(PKG, a.out)
    if os.path.exists(out):
        sys.exit(f"{a.out} exists; a validation record is never overwritten")
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    n_ok = sum(i["ok"] for i in checks)
    print(json.dumps({"passed": passed, "checks": f"{n_ok} of {len(checks)}",
                      "corruptions_rejected": f"{sum(t['rejected'] for t in tests)} of {len(tests)}", "seconds": rec["seconds"]}))
    for i in checks:
        if not i["ok"]:
            print("FAIL", i["name"], i["detail"])
    for t in tests:
        if not t["rejected"]:
            print("NOT REJECTED", t["name"])
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
