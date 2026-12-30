"""Second implementation for AMENDMENT-9 (second judge family) and AMENDMENT-10 (five-seed probe retraining).

python3 validate/validate_amendment9_10.py --arm a9|a10 [--n-boot 10000] [--out ...]
python3 validate/validate_amendment9_10.py --selftest   (dry-run files in private/scratch-a9a10dry, no run output)

Inputs: raw labels.jsonl, scores.jsonl, features/*.npz and probes/*.safetensors of each run, PROTOCOL.md (cohort
rule, merge rule, AUC and within-trace definitions, problem-cluster bootstrap) and AMENDMENT-9.md / AMENDMENT-10.md
(endpoint lists, unit of resampling, split rule). Imports nothing from src/ or scripts/; arithmetic helpers come from
validate/validate_run.py (validator code). Own resampling stream: numpy default_rng(9010).

The real arms are refused until their run record exists, so no partial outcome is read.
"""
import argparse
import copy
import glob
import hashlib
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_run as V  # noqa: E402  (validator arithmetic only)

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = {22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367}
SMOKE = {10, 21}
COHORT = sorted(set(range(500)) - DEV - SMOKE)
JUDGE1 = "results/cohort-run-4"
TRAIN_FILE = "private/src-clone/reasoning_models_probing/initial_cot/DeepSeek-R1-Distill-Qwen-1.5B_math-train_rollout_temperature0.6.jsonl"
TRAIN_SHA = "6d7c766232014dedab6d1b059a12b3131188f8481ab580fb6121fb77d93b6f74"
SEAL = "results/freeze-amendment-9-10.json"
EXACT = 1e-12
PROBE_TOL = 1e-5
AUC_TOL = 1e-6  # producer scores in float32 torch, this file in float64 numpy
STREAM = 9010
METRICS = ("pooled_auc", "within_auc_pairs", "within_auc_traces", "pooled_minus_within")


def P(*a):
    return os.path.join(PKG, *a)


def rows_by_id(path):
    return {int(r["id"]): r for r in V.read_jsonl(path)}


class Table:
    """Per-trace chunk scores and labels for a fixed id list (traces with no chunk keep an empty slot)."""

    def __init__(self, ids, scores, labels):
        self.ids = list(ids)
        self.s = [np.asarray(scores.get(i, []), float) for i in self.ids]
        self.y = [np.asarray(labels.get(i, []), bool) for i in self.ids]

    def point(self):
        s = np.concatenate(self.s) if self.s else np.zeros(0)
        y = np.concatenate(self.y) if self.y else np.zeros(0, bool)
        wc = wp = 0.0
        per = []
        for a, b in zip(self.s, self.y):
            if len(b) and b.any() and not b.all():
                c, n = V.within_counts(a, b)
                wc, wp = wc + c, wp + n
                per.append(c / n)
        pooled = V.auc(s, y)
        npos = int(y.sum())
        return {"pooled_auc": pooled, "within_auc_pairs": wc / wp, "within_auc_traces": float(np.mean(per)),
                "pooled_minus_within": pooled - wc / wp, "n_traces": len(self.ids), "n_chunks": int(len(y)),
                "positive_rate": npos / len(y), "traces_with_both_classes": len(per), "within_pairs": int(wp),
                "all_pairs": npos * (len(y) - npos)}

    def boot_stats(self, counts):
        """Every metric for trace multiplicities counts (B x T); within-trace pairs never cross copies."""
        s = np.concatenate(self.s)
        y = np.concatenate(self.y)
        owner = np.concatenate([[k] * len(a) for k, a in enumerate(self.s)]).astype(int)
        d = s[y][:, None] - s[~y][None, :]
        cmp = (d > 0) + 0.5 * (d == 0)
        wc, wp, at, mx = (np.zeros(len(self.ids)) for _ in range(4))
        for k, (a, b) in enumerate(zip(self.s, self.y)):
            if len(b) and b.any() and not b.all():
                wc[k], wp[k] = V.within_counts(a, b)
                at[k], mx[k] = wc[k] / wp[k], 1.0
        w = counts[:, owner]
        wpos, wneg = w[:, y], w[:, ~y]
        with np.errstate(all="ignore"):
            pooled = np.einsum("bi,ij,bj->b", wpos, cmp, wneg) / (wpos.sum(1) * wneg.sum(1))
            within = (counts * wc).sum(1) / (counts * wp).sum(1)
            traces = (counts * at).sum(1) / (counts * mx).sum(1)
        return {"pooled_auc": pooled, "within_auc_pairs": within, "within_auc_traces": traces,
                "pooled_minus_within": pooled - within}


def draw_counts(n, n_boot, rng):
    draws = rng.integers(0, n, size=(n_boot, n))
    c = np.zeros((n_boot, n))
    np.add.at(c, (np.repeat(np.arange(n_boot), n), draws.ravel()), 1)
    return c


def summarize(v):
    v = v[np.isfinite(v)]
    return {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "n_finite": int(len(v))}


def boot_in_chunks(tables, n, n_boot, rng, pairs=(), batch=250):
    out = {k: {m: [] for m in METRICS} for k in list(tables) + [f"{a}_minus_{b}" for a, b in pairs]}
    for start in range(0, n_boot, batch):
        c = draw_counts(n, min(batch, n_boot - start), rng)
        st = {k: t.boot_stats(c) for k, t in tables.items()}
        for k in tables:
            for m in METRICS:
                out[k][m].append(st[k][m])
        for a, b in pairs:
            for m in METRICS:
                out[f"{a}_minus_{b}"][m].append(st[a][m] - st[b][m])
    return {k: {m: summarize(np.concatenate(v)) for m, v in d.items()} for k, d in out.items()}


class Rec:
    def __init__(self):
        self.checks = []

    def ok(self, name, cond, detail=""):
        self.checks.append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})

    def close(self, name, a, b, tol):
        bad = a is None or b is None or not (abs(float(a) - float(b)) <= tol)
        self.ok(name, not bad, f"report {b} recomputed {a} tol {tol}")

    @property
    def passed(self):
        return all(c["ok"] for c in self.checks)


def seal_check(r):
    seal = json.load(open(P(SEAL)))
    for f, h in seal["files"].items():
        r.ok(f"seal {f}", V.sha256(P(f)) == h)


def expected_labels_r2(rec):
    """PROTOCOL Methods step 2 with the undecided case made explicit (added 13 Dec, fix round 2 validation).

    A chunk keeps a label when math-verify decides or, failing that, when the judge gives a verdict. A chunk whose
    judge result exists but that neither math-verify nor the judge decides has no correctness label, so like an
    unanswered chunk it merges forward (PROTOCOL: labels come from math-verify, 'otherwise the judge's verdict';
    with no verdict there is no label). V.expected_labels kept such a chunk as None; no cohort-run-4 or a9 row has
    one, the a10 training set has one (id 411), which is where the first a10 validation record failed.
    """
    out = []
    for v, sym in zip(rec["verdicts"], rec["symbolic"]):
        if v["result"] is None:
            continue
        lab = sym if sym is not None else v["correctness"]
        if lab is None:
            continue
        out.append(bool(lab))
    return out


def merge_check(r, name, labels_rows, scores_rows):
    bad = [i for i, rec in labels_rows.items() if expected_labels_r2(rec) != rec["labels"]
           or len(rec["verdicts"]) != rec["n_raw_chunks"]]
    r.ok(f"{name}: merge rule reproduces every labels.jsonl label list", not bad, f"bad ids {bad[:5]}")
    undecided = sorted(i for i, rec in labels_rows.items()
                       for v, s in zip(rec["verdicts"], rec["symbolic"])
                       if v["result"] is not None and s is None and v["correctness"] is None)
    r.ok(f"{name}: undecided chunks (result, no math-verify decision, no judge verdict) counted", True,
         f"{len(undecided)} chunks in ids {sorted(set(undecided))[:10]}")
    bad = [i for i, s in scores_rows.items() if i not in labels_rows or list(s["labels"]) != list(labels_rows[i]["labels"])
           or not (len(s["probe"]) == len(s["labels"]) == len(s["token_lengths"]))]
    r.ok(f"{name}: scores.jsonl labels equal labels.jsonl and lengths agree", not bad, f"bad ids {bad[:5]}")
    unscored = sorted(i for i, rec in labels_rows.items() if rec["labels"] and i not in scores_rows)
    r.ok(f"{name}: every trace with a label is scored", not unscored, f"unscored {unscored[:5]}")


def probe_check(r, name, run, scores_rows, weights):
    worst, missing = 0.0, []
    for i, s in scores_rows.items():
        f = P(run, "features", f"{i}.npz")
        if not os.path.exists(f):
            missing.append(i)
            continue
        z = np.load(f)
        x = z["chunks"].astype(np.float64)
        worst = max(worst, float(np.max(np.abs(V.probe_apply(weights, x) - np.asarray(s["probe"])))) if len(x) else 0.0,
                    abs(float(V.probe_apply(weights, z["question"].astype(np.float64)[None])[0]) - s["probe_question_only"]))
    r.ok(f"{name}: frozen released probe reproduces every stored score", not missing and worst <= PROBE_TOL,
         f"max abs diff {worst:.2e}, missing features {missing[:5]}")


def compare_points(r, prefix, mine, rep, tol):
    for k, v in mine.items():
        if k in rep:
            r.close(f"{prefix} {k}", v, rep[k], tol if isinstance(v, float) else 0)


def compare_bounds(r, prefix, mine, rep, tol):
    for m in METRICS:
        if m in rep and m in mine:
            for e in ("lo", "hi"):
                r.close(f"{prefix} {m} {e} (own stream)", mine[m][e], rep[m][e], tol)


# ---------------------------------------------------------------- AMENDMENT-9

def load_a9(j2, report):
    d = {"lab1": rows_by_id(P(JUDGE1, "labels.jsonl")), "sc1": rows_by_id(P(JUDGE1, "scores.jsonl")),
         "lab2": rows_by_id(P(j2, "labels.jsonl")), "sc2": rows_by_id(P(j2, "scores.jsonl")),
         "rep": json.load(open(P(report))), "run": j2}
    d["probe_w"] = V.load_safetensors(V.PROBE)
    return d


def run_a9(d, n_boot, bound_tol, full=True):
    r = Rec()
    rep = d["rep"]
    c = set(COHORT)
    lab1 = {i: v for i, v in d["lab1"].items() if i in c}
    lab2 = {i: v for i, v in d["lab2"].items() if i in c}
    r.ok("a9: judge-2 labels cover every one of the 486 cohort ids", sorted(lab2) == COHORT, f"{len(lab2)} cohort rows")
    if full and not d.get("selftest"):
        r.ok("a9: judge-2 labels hold no row outside the cohort", len(d["lab2"]) == len(COHORT), f"{len(d['lab2'])} rows")
    merge_check(r, "a9 judge2", lab2, {i: v for i, v in d["sc2"].items() if i in c})
    if full:
        r.ok("a9: probe file hash", V.sha256(V.PROBE) == V.PROBE_SHA)
        probe_check(r, "a9 judge2", d["run"], {i: v for i, v in d["sc2"].items() if i in c}, d["probe_w"])
    for i in lab2:
        if i not in lab1 or lab2[i]["question"] != lab1[i]["question"] or lab2[i]["n_raw_chunks"] != lab1[i]["n_raw_chunks"]:
            r.ok(f"a9: same trace and chunking as judge 1 (id {i})", False)
            break
    else:
        r.ok("a9: same questions and raw chunking as judge 1 on every cohort trace", True)

    def mixed(lab):
        return {i for i, v in lab.items() if any(v["labels"]) and not all(v["labels"])}
    m1, m2 = mixed(lab1), mixed(lab2)
    mine_mixed = {"judge1": len(m1), "judge2": len(m2), "judge1_mixed_still_mixed": len(m1 & m2),
                  "judge2_only": len(m2 - m1), "judge1_only": len(m1 - m2)}
    compare_points(r, "a9 mixed", mine_mixed, rep["mixed"], 0)
    both = j1o = j2o = agree = 0
    for i in COHORT:
        if i not in lab1 or i not in lab2:
            continue
        for v1, v2, s1, s2 in zip(lab1[i]["verdicts"], lab2[i]["verdicts"], lab1[i]["symbolic"], lab2[i]["symbolic"]):
            a1, a2 = v1["result"] is not None, v2["result"] is not None
            both += a1 and a2
            j1o += a1 and not a2
            j2o += a2 and not a1
            if a1 and a2:
                agree += (s1 if s1 is not None else v1["correctness"]) == (s2 if s2 is not None else v2["correctness"])
    mine_mp = {"answered_by_both": both, "answered_by_judge1_only": j1o, "answered_by_judge2_only": j2o,
               "label_agreement_where_both": agree / both if both else float("nan")}
    compare_points(r, "a9 merge points", mine_mp, rep["merge_points"], EXACT)
    fw = sum(v.get("failed_windows", 0) for v in lab2.values())
    nw = sum(len(v.get("raw_replies", [])) for v in lab2.values())
    r.close("a9 judge2 failed windows", fw, rep["judge2_failed_windows"], 0)
    r.close("a9 judge2 windows", nw, rep["judge2_windows"], 0)
    unit = sorted(set(lab1) | set(lab2))
    r.close("a9 union unit size", len(unit), rep["cohort_traces"], 0)
    sc = lambda rows: {i: v["probe"] for i, v in rows.items()}  # noqa: E731
    lb = lambda rows: {i: v["labels"] for i, v in rows.items()}  # noqa: E731
    t1 = Table(unit, sc(d["sc1"]), lb(d["sc1"]))
    t2 = Table(unit, sc(d["sc2"]), lb(d["sc2"]))
    points = {"judge1": t1.point(), "judge2": t2.point()}
    for k in points:
        compare_points(r, f"a9 point {k}", points[k], rep["point"][k], EXACT)
    mixed_ids = sorted(m1)
    pm = {"judge1": Table(mixed_ids, sc(d["sc1"]), lb(d["sc1"])).point(),
          "judge2": Table(mixed_ids, sc(d["sc2"]), lb(d["sc2"])).point()}
    rm = rep.get("on_judge1_mixed_traces", {})
    r.close("a9 mixed-subset n", len(mixed_ids), rm.get("n"), 0)
    for k in pm:
        compare_points(r, f"a9 mixed-subset point {k}", pm[k], rm.get("point", {}).get(k, {}), EXACT)
    boots = None
    if n_boot:
        rng = np.random.default_rng(STREAM)
        boots = boot_in_chunks({"judge1": t1, "judge2": t2}, len(unit), n_boot, rng, pairs=[("judge2", "judge1")])
        for k in boots:
            compare_bounds(r, f"a9 boot {k}", boots[k], rep["bootstrap"]["0"].get(k, {}), bound_tol)
    return r, {"mixed": mine_mixed, "merge_points": mine_mp, "point": points, "mixed_subset_point": pm,
               "bootstrap_stream_9010": boots, "n_traces_unit": len(unit),
               "scored_traces": {"judge1": sum(i in d["sc1"] for i in unit), "judge2": sum(i in d["sc2"] for i in unit)}}


def a9_corruptions(d, n_boot, bound_tol):
    def mutate(fn):
        e = copy.deepcopy(d)
        fn(e)
        r, _ = run_a9(e, 0, bound_tol, full=False)
        return not r.passed

    def mixed_id(e):
        return next(i for i in COHORT if i in e["sc2"] and any(e["sc2"][i]["labels"]) and not all(e["sc2"][i]["labels"]))

    def reorder(e):
        s = e["sc2"][mixed_id(e)]
        y = s["labels"]
        a, b = y.index(True), y.index(False)
        s["probe"][a], s["probe"][b] = s["probe"][b], s["probe"][a]

    def score(e):
        e["sc2"][mixed_id(e)]["probe"][0] += 0.3

    def member(e):
        e["lab2"].pop(COHORT[5])

    def flip(e):
        i = mixed_id(e)
        e["sc2"][i]["labels"][0] = not e["sc2"][i]["labels"][0]

    def report_point(e):
        e["rep"]["point"]["judge2"]["within_auc_traces"] += 0.001

    def report_mixed(e):
        e["rep"]["mixed"]["judge1_mixed_still_mixed"] -= 1

    tests = {"reorder two chunk scores inside a mixed trace": reorder, "change one chunk score": score,
             "drop one cohort trace from judge-2 labels": member, "flip one judge-2 chunk label": flip,
             "reported within_auc_traces changed": report_point, "reported still-mixed count changed": report_mixed}
    return [{"name": k, "rejected": mutate(f)} for k, f in tests.items()]


# ---------------------------------------------------------------- AMENDMENT-10

def probe32(w, x):
    w = {k: v.astype(np.float32) for k, v in w.items()}
    x = np.asarray(x, np.float32)
    with np.errstate(all="ignore"):
        h = np.maximum(x @ w["hidden.weight"].T + w["hidden.bias"], np.float32(0))
        z = h @ w["output.weight"].T + w["output.bias"]
        return (np.float32(1) / (np.float32(1) + np.exp(-z[..., 0]))).astype(np.float64)


def sk_split(ids, test_size=0.2, seed=42):
    """scikit-learn train_test_split(ids, test_size=0.2, random_state=42) written out: ShuffleSplit with
    n_test = ceil(0.2 n), permutation from RandomState(42)."""
    n = len(ids)
    n_test = math.ceil(test_size * n)
    perm = np.random.RandomState(seed).permutation(n)
    return [ids[k] for k in perm[n_test:n]], [ids[k] for k in perm[:n_test]]


def load_a10(run, report, train_labels=True):
    d = {"run": run, "rep": json.load(open(P(report))), "sc_train": rows_by_id(P(run, "scores.jsonl")),
         "lab_train": rows_by_id(P(run, "labels.jsonl")) if train_labels else None,
         "sc1": rows_by_id(P(JUDGE1, "scores.jsonl")), "probes": {}}
    for f in sorted(glob.glob(P(run, "probes", "seed-*.safetensors"))):
        d["probes"][int(os.path.basename(f)[5:-12])] = V.load_safetensors(f)
    d["probe_w"] = V.load_safetensors(V.PROBE)
    d["feat"] = {i: np.load(P(JUDGE1, "features", f"{i}.npz")) for i in d["sc1"] if i in set(COHORT)}
    return d


def run_a10(d, n_boot, bound_tol, full=True):
    r = Rec()
    rep = d["rep"]
    r.ok("a10: five seed probes 0 to 4", sorted(d["probes"]) == [0, 1, 2, 3, 4], sorted(d["probes"]))
    if d["lab_train"] is not None:
        r.ok("a10: training file hash", V.sha256(P(TRAIN_FILE)) == TRAIN_SHA)
        r.ok("a10: labels for MATH-train ids 0 to 999", sorted(d["lab_train"]) == list(range(1000)), len(d["lab_train"]))
        merge_check(r, "a10 train", d["lab_train"], d["sc_train"])
        cohort_q = {" ".join(d["feat_q"][i].split()) for i in d["feat_q"]} if "feat_q" in d else set()
        leak = [i for i, v in d["lab_train"].items() if " ".join(v["question"].split()) in cohort_q]
        r.ok("a10: no MATH-train question equals a cohort question", not leak, f"{len(leak)} overlaps")
    tids = sorted(d["sc_train"])
    tr, va = sk_split(tids)
    for part, ids in (("train", tr), ("val", va)):
        y = np.concatenate([np.asarray(d["sc_train"][i]["labels"], float) for i in ids])
        r.close(f"a10 split {part} traces", len(ids), rep[part]["traces"], 0)
        r.close(f"a10 split {part} chunks", len(y), rep[part]["chunks"], 0)
        r.close(f"a10 split {part} positive rate (float32 mean)", float(y.mean()), rep[part]["positive_rate"], 1e-7)
    r.ok("a10: train and val share no trace", not set(tr) & set(va))
    eval_ids = sorted(d["feat"])
    lab = {i: d["sc1"][i]["labels"] for i in eval_ids}
    r.close("a10 eval traces", len(eval_ids), rep["eval_traces"], 0)

    def scores_for(w):
        # AMENDMENT-10 trains and scores in float32; float64 reorders near-equal question-only scores (seen in the self-test)
        s = {i: probe32(w, d["feat"][i]["chunks"]) for i in eval_ids}
        q = {i: np.full(len(lab[i]), float(probe32(w, d["feat"][i]["question"][None])[0])) for i in eval_ids}
        return s, q
    tables, points = {}, {}
    for name, w in [("released", d["probe_w"])] + [(f"seed{k}", d["probes"][k]) for k in sorted(d["probes"])]:
        s, q = scores_for(w)
        tables[name] = Table(eval_ids, s, lab)
        points[name] = tables[name].point()
        points[name]["question_only_pooled_auc"] = Table(eval_ids, q, lab).point()["pooled_auc"]
    if full:
        stored = max(float(np.max(np.abs(tables["released"].s[k] - np.asarray(d["sc1"][i]["probe"]))))
                     for k, i in enumerate(eval_ids) if len(lab[i]))
        r.ok("a10: released probe on stored features reproduces cohort-run-4 scores", stored <= PROBE_TOL, f"{stored:.2e}")
    compare_points(r, "a10 released point", points["released"], rep["released_probe"]["point"], AUC_TOL)
    for k in sorted(d["probes"]):
        compare_points(r, f"a10 seed{k} point", points[f"seed{k}"], rep["seeds"][str(k)]["point"], AUC_TOL)
    across = {}
    for m in METRICS + ("question_only_pooled_auc",):
        v = np.array([points[f"seed{k}"][m] for k in sorted(d["probes"])])
        across[m] = {"mean": float(v.mean()), "sd_ddof0": float(v.std()), "sd_ddof1": float(v.std(ddof=1)),
                     "min": float(v.min()), "max": float(v.max())}
        ra = rep["across_seeds"][m]
        for e in ("mean", "min", "max"):
            r.close(f"a10 across seeds {m} {e}", across[m][e], ra[e], AUC_TOL)
        r.ok(f"a10 across seeds {m} sd (ddof 0 or 1)", min(abs(across[m]["sd_ddof0"] - ra["sd"]), abs(across[m]["sd_ddof1"] - ra["sd"])) <= AUC_TOL,
             f"report {ra['sd']} ddof0 {across[m]['sd_ddof0']} ddof1 {across[m]['sd_ddof1']}")
    boots = None
    if n_boot:
        rng = np.random.default_rng(STREAM)
        boots = boot_in_chunks(tables, len(eval_ids), n_boot, rng, pairs=[(f"seed{k}", "released") for k in sorted(d["probes"])])
        for k in boots:
            compare_bounds(r, f"a10 boot {k}", boots[k], rep["bootstrap_0"].get(k, {}), bound_tol)
    b0 = rep["bootstrap_0"]
    side = lambda iv: "above" if iv["lo"] > 0.5 else ("below" if iv["hi"] < 0.5 else "includes")  # noqa: E731
    reading = {m: {k: side(b0[k][m]) for k in b0 if "minus" not in k} for m in ("within_auc_pairs", "within_auc_traces")}
    stable = all(len(set(v.values())) == 1 for v in reading.values())
    return r, {"point": points, "across_seeds": across, "bootstrap_stream_9010": boots,
               "reading_rule_sides_from_report_stream_0": reading, "stable_to_retraining": stable}


def a10_corruptions(d, bound_tol):
    def mutate(fn):
        e = copy.copy(d)
        e["rep"] = copy.deepcopy(d["rep"])
        e["probes"] = {k: dict(v) for k, v in d["probes"].items()}
        e["sc1"] = copy.deepcopy(d["sc1"])
        e["sc_train"] = copy.deepcopy(d["sc_train"])
        fn(e)
        r, _ = run_a10(e, 0, bound_tol, full=False)
        return not r.passed

    def weight(e):
        w = e["probes"][2]["output.bias"].copy()
        w += 0.5
        e["probes"][2]["output.bias"] = w
        e["probes"][2]["hidden.bias"] = e["probes"][2]["hidden.bias"] + 0.2

    def flip(e):
        i = next(i for i in COHORT if i in e["sc1"] and len(e["sc1"][i]["labels"]) > 1)
        e["sc1"][i]["labels"][0] = not e["sc1"][i]["labels"][0]

    def member(e):
        e["feat"] = dict(d["feat"])
        e["feat"].pop(sorted(e["feat"])[3])

    def report_point(e):
        e["rep"]["seeds"]["3"]["point"]["within_auc_pairs"] += 0.002

    def summary(e):
        e["rep"]["across_seeds"]["within_auc_traces"]["min"] += 0.002

    def split(e):
        e["sc_train"].pop(sorted(e["sc_train"])[0])

    tests = {"seed-2 probe weights changed": weight, "flip one eval chunk label": flip, "drop one eval trace": member,
             "reported seed-3 within_auc_pairs changed": report_point, "reported across-seed minimum changed": summary,
             "training membership changed (split shifts)": split}
    return [{"name": k, "rejected": mutate(f)} for k, f in tests.items()]


def write(out, rec):
    os.makedirs(os.path.dirname(P(out)), exist_ok=True)
    with open(P(out), "w") as f:
        json.dump(rec, f, indent=1, allow_nan=True)
    n = len(rec["checks"])
    print(json.dumps({"out": out, "passed": rec["passed"], "checks": f"{sum(c['ok'] for c in rec['checks'])} of {n}",
                      "corruptions": f"{sum(t['rejected'] for t in rec['corruption_tests'])} of {len(rec['corruption_tests'])}",
                      "failed": [c["name"] for c in rec["checks"] if not c["ok"]][:10]}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["a9", "a10"])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--out")
    a = ap.parse_args()
    seal_r = Rec()
    seal_check(seal_r)
    if a.selftest:
        dry = "private/scratch-a9a10dry"
        # the dry reports used 200 and 50 resamples, so their bounds and this stream differ by more than 0.01
        tol = 0.05
        d9 = load_a9(f"{dry}/run", f"{dry}/a9.json")
        d9["lab1"] = rows_by_id(P(f"{dry}/run", "labels.jsonl"))
        d9["selftest"] = True
        r9, rec9 = run_a9(d9, 400, tol)
        r9.close("a9 selftest: judge2 minus judge1 is exactly 0 when both judges are the same run",
                 max(abs(rec9["bootstrap_stream_9010"]["judge2_minus_judge1"][m][e]) for m in METRICS for e in ("lo", "hi")), 0.0, 0)
        d10 = load_a10(f"{dry}/a10", f"{dry}/a10.json", train_labels=False)
        r10, rec10 = run_a10(d10, 200, tol)
        checks = seal_r.checks + r9.checks + r10.checks
        corr = a9_corruptions(d9, 0, tol) + a10_corruptions(d10, tol)
        rec = {"validator": "validate/validate_amendment9_10.py --selftest",
               "scope": "code self-test on the pre-seal dry-run files (cohort-run-4 as both judges; a probe trained on the test set). Not a validation of AMENDMENT-9 or AMENDMENT-10: no second-judge or MATH-train output existed when this ran.",
               "inputs": {f: V.sha256(P(f)) for f in (f"{dry}/a9.json", f"{dry}/a10.json", f"{JUDGE1}/scores.jsonl", f"{JUDGE1}/labels.jsonl")},
               "bound_tolerance": tol, "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in corr),
               "checks": checks, "corruption_tests": corr,
               "recomputed": {"a9": {k: rec9[k] for k in ("mixed", "merge_points", "n_traces_unit", "scored_traces")},
                              "a10_across_seeds": rec10["across_seeds"]}}
        write(a.out or "results/amendment-9-10-validator-selftest.json", rec)
        return
    run = {"a9": "results/a9-judge2-1", "a10": "results/a10-retrain-1"}[a.arm]
    if not os.path.exists(P(run + ".run-record.json")):
        sys.exit(f"refused: {run}.run-record.json does not exist yet, so the arm has not finished")
    if a.arm == "a9":
        d = load_a9(run, f"{run}/amendment-9.json")
        r, recd = run_a9(d, a.n_boot, 0.01)
        corr = a9_corruptions(d, 0, 0.01)
    else:
        d = load_a10(run, f"{run}/amendment-10.json")
        d["feat_q"] = {i: v["question"] for i, v in rows_by_id(P(JUDGE1, "labels.jsonl")).items() if i in set(COHORT)}
        r, recd = run_a10(d, a.n_boot, 0.01)
        corr = a10_corruptions(d, 0.01)
    checks = seal_r.checks + r.checks
    rep_path = f"{run}/amendment-{a.arm[1:]}.json"
    rec = {"validator": f"validate/validate_amendment9_10.py --arm {a.arm}",
           "inputs": {f: V.sha256(P(f)) for f in (rep_path, f"{run}/scores.jsonl", f"{run}/labels.jsonl", f"{JUDGE1}/scores.jsonl")},
           "bound_tolerance": 0.01, "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in corr),
           "checks": checks, "corruption_tests": corr, "recomputed": recd}
    write(a.out or f"results/amendment-{a.arm[1:]}-validation.json", rec)


if __name__ == "__main__":
    main()
