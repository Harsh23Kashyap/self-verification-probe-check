"""Independent validator for one run directory (labels.jsonl, scores.jsonl, features/, analysis.json).

Written from PROTOCOL.md and the paper's metric definitions (pooled ROC-AUC with ties as one half,
ECE over 10 equal-width bins, Brier) without importing any package code. It recomputes every
reported number from the raw outputs, checks identities, the split and the input hashes, then
plants corruptions in memory and confirms each one is rejected.

Usage: python validate/validate_run.py --run results/dev --split dev --out results/dev-validation.json
"""
import argparse
import copy
import glob
import hashlib
import json
import os
import struct

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACES = "private/src-clone/reasoning_models_probing/initial_cot/DeepSeek-R1-Distill-Qwen-1.5B_math_500_rollout_temperature0.6.jsonl"
TRACES_SHA = "b366d3a18223b760deb64acda6596bcf8d071fad730c4c4a6071e5da597d2e9b"
PROBE = "../../cache/models/reasoning-models-probing-probes/qwen1.5b-math-hs16-lr0.001-wd0.01-alpha2.0.safetensors"
PROBE_SHA = "57a9180afe0dc23455e01d320e1efcb02e6d8fcd7a6604ac2918bf6fd2fe53e4"
DEV_IDS = [22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367]
EXPOSED_IDS = [10, 21]
EXACT = 1e-9
PROBE_TOL = 1e-5
BOOT_TOL = 0.02


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_safetensors(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        header = json.loads(f.read(n))
        body = f.read()
    out = {}
    for name, meta in header.items():
        if name == "__metadata__":
            continue
        assert meta["dtype"] == "F32", meta
        a, b = meta["data_offsets"]
        out[name] = np.frombuffer(body[a:b], dtype="<f4").reshape(meta["shape"]).astype(np.float64)
    return out


def probe_apply(w, x):
    # numpy 2 with Apple Accelerate raises spurious floating-point flags in matmul; outputs are checked finite
    with np.errstate(all="ignore"):
        return _probe_apply(w, x)


def _probe_apply(w, x):
    h = np.maximum(x @ w["hidden.weight"].T + w["hidden.bias"], 0.0)
    z = h @ w["output.weight"].T + w["output.bias"]
    return 1.0 / (1.0 + np.exp(-z[..., 0]))


def auc(scores, labels):
    """Mann-Whitney ROC-AUC over all positive-negative pairs, ties one half."""
    s = np.asarray(scores, float)
    y = np.asarray(labels, bool)
    pos, neg = s[y], s[~y]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    d = pos[:, None] - neg[None, :]
    return float(((d > 0).sum() + 0.5 * (d == 0).sum()) / d.size)


def within_counts(scores, labels):
    s = np.asarray(scores, float)
    y = np.asarray(labels, bool)
    d = s[y][:, None] - s[~y][None, :]
    return float((d > 0).sum() + 0.5 * (d == 0).sum()), int(d.size)


def ece(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    idx = np.minimum((p * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(total)


def point_metrics(traces):
    """traces: list of dicts with probe, labels, q (question-only score)."""
    s = np.concatenate([t["probe"] for t in traces])
    y = np.concatenate([t["labels"] for t in traces]).astype(bool)
    q = np.concatenate([[t["q"]] * len(t["labels"]) for t in traces])
    tm = np.concatenate([[float(np.mean(t["probe"]))] * len(t["labels"]) for t in traces])
    conc = pairs = pconc = 0.0
    per_trace = []
    mixed = 0
    for t in traces:
        lab = np.asarray(t["labels"], bool)
        if lab.all() or not lab.any():
            continue
        mixed += 1
        c, n = within_counts(t["probe"], lab)
        pc, _ = within_counts(np.arange(len(lab)), lab)
        conc += c
        pconc += pc
        pairs += n
        per_trace.append(c / n)
    npos = int(y.sum())
    return {
        "n_traces": len(traces),
        "n_chunks": int(len(y)),
        "positive_rate": npos / len(y),
        "traces_with_both_classes": mixed,
        "within_pairs": int(pairs),
        "all_pairs": npos * (len(y) - npos),
        "within_pair_fraction": pairs / (npos * (len(y) - npos)),
        "pooled_auc": auc(s, y),
        "within_auc_pairs": conc / pairs if pairs else float("nan"),
        "within_auc_traces": float(np.mean(per_trace)) if per_trace else float("nan"),
        "ece": ece(s, y),
        "brier": float(np.mean((s - y) ** 2)),
        "accuracy_at_0.5": float(np.mean((s >= 0.5) == y)),
        "question_only_probe_pooled_auc": auc(q, y),
        "trace_mean_probe_pooled_auc": auc(tm, y),
        "position_within_auc_pairs": pconc / pairs if pairs else float("nan"),
    }


def bootstrap(traces, n_boot, seed):
    """Problem-cluster bootstrap with weights: a trace drawn k times contributes k copies; copies
    pair with each other in the pooled AUC but never form within-trace pairs."""
    s = np.concatenate([t["probe"] for t in traces])
    y = np.concatenate([t["labels"] for t in traces]).astype(bool)
    owner = np.concatenate([[i] * len(t["labels"]) for i, t in enumerate(traces)])
    d = s[y][:, None] - s[~y][None, :]
    cmp = (d > 0) + 0.5 * (d == 0)
    wc = np.zeros(len(traces))
    wp = np.zeros(len(traces))
    pc = np.zeros(len(traces))
    for i, t in enumerate(traces):
        lab = np.asarray(t["labels"], bool)
        if lab.all() or not lab.any():
            continue
        wc[i], wp[i] = within_counts(t["probe"], lab)
        pc[i], _ = within_counts(np.arange(len(lab)), lab)
    rng = np.random.default_rng(seed)
    n = len(traces)
    draws = rng.integers(0, n, size=(n_boot, n))
    counts = np.zeros((n_boot, n))
    np.add.at(counts, (np.repeat(np.arange(n_boot), n), draws.ravel()), 1)
    w = counts[:, owner]
    wpos, wneg = w[:, y], w[:, ~y]
    with np.errstate(all="ignore"):
        pooled = ((wpos @ cmp) * wneg).sum(1) / (wpos.sum(1) * wneg.sum(1))
        within = (counts @ wc) / (counts @ wp)
        pos_within = (counts @ pc) / (counts @ wp)
    stats = {"pooled_auc": pooled, "within_auc_pairs": within,
             "pooled_minus_within": pooled - within, "within_minus_position": within - pos_within}
    out = {}
    for k, v in stats.items():
        v = v[np.isfinite(v)]
        out[k] = {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "sd": float(np.std(v))}
    return out


def expected_labels(rec):
    """PROTOCOL Methods step 2: answered chunks keep a label (math-verify when it decides, else the
    judge); unanswered chunks merge forward; trailing unanswered chunks are dropped."""
    out = []
    for v, sym in zip(rec["verdicts"], rec["symbolic"]):
        if v["result"] is None:
            continue
        out.append(sym if sym is not None else v["correctness"])
    return out


def load_inputs(run):
    rd = os.path.join(PKG, run)
    data = {
        "labels": read_jsonl(os.path.join(rd, "labels.jsonl")),
        "scores": read_jsonl(os.path.join(rd, "scores.jsonl")),
        "analysis": json.load(open(os.path.join(rd, "analysis.json"))),
        "features": {},
    }
    for f in sorted(glob.glob(os.path.join(rd, "features", "*.npz"))):
        z = np.load(f, allow_pickle=False)
        data["features"][int(os.path.basename(f)[:-4])] = {"chunks": z["chunks"], "question": z["question"]}
    return data


def run_checks(data, split, released, probe_w, n_boot):
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    labels = {r["id"]: r for r in data["labels"]}
    scores = {r["id"]: r for r in data["scores"]}
    a = data["analysis"]

    # split and membership
    derived = sorted(np.random.default_rng(291).choice(500, 12, replace=False).tolist())
    check("dev ids rederived from default_rng(291).choice(500, 12)", derived == DEV_IDS, str(derived))
    cohort = sorted(set(range(500)) - set(DEV_IDS) - set(EXPOSED_IDS))
    check("cohort size 486 and disjoint from dev and exposed ids", len(cohort) == 486)
    want = DEV_IDS if split == "dev" else cohort
    ids_l = [r["id"] for r in data["labels"]]
    ids_s = [r["id"] for r in data["scores"]]
    check("labels.jsonl ids equal the split", sorted(ids_l) == sorted(want) and len(set(ids_l)) == len(ids_l), f"{len(ids_l)} ids")
    check("scores.jsonl ids equal labels.jsonl ids, same order", ids_s == ids_l, f"{len(ids_s)} ids")
    check("feature files equal labels.jsonl ids", sorted(data["features"]) == sorted(ids_l), f"{len(data['features'])} files")
    check("no exposed id in run", not (set(ids_l) & set(EXPOSED_IDS)))

    # identities against the released traces
    bad_q = [i for i in ids_l if labels[i]["question"] != released[i]["instruction"] or labels[i]["answer"] != released[i]["answer"]]
    check("question and reference answer equal the released file", not bad_q, f"mismatched ids {bad_q}")
    bad_lab = []
    for i in ids_l:
        r = labels[i]
        exp = expected_labels(r)
        n = r["n_raw_chunks"]
        if (len(r["verdicts"]) != n or len(r["symbolic"]) != n or len(r["label_sources"]) != n
                or r["labels"] != exp or len(r["merged_chunks"]) != len(exp)):
            bad_lab.append(i)
    check("labels follow from verdicts and math-verify (merge rule)", not bad_lab, f"bad ids {bad_lab}")
    bad_copy = [i for i in ids_l if scores[i]["labels"] != labels[i]["labels"]]
    check("scores.jsonl labels equal labels.jsonl labels", not bad_copy, f"bad ids {bad_copy}")
    bad_len = [i for i in ids_l if not (len(scores[i]["probe"]) == len(scores[i]["labels"]) == len(scores[i]["token_lengths"])
                                         == data["features"][i]["chunks"].shape[0])]
    check("per-trace lengths agree (probe, labels, token_lengths, feature rows)", not bad_len, f"bad ids {bad_len}")
    bad_mono = [i for i in ids_l if np.any(np.diff(scores[i]["token_lengths"]) <= 0)]
    check("prefix token lengths strictly increase", not bad_mono, f"bad ids {bad_mono}")

    # probe scores recomputed from stored features
    max_dev = max_dev_q = 0.0
    nonfinite = 0
    for i in ids_l:
        f = data["features"][i]
        p = probe_apply(probe_w, f["chunks"].astype(np.float64))
        nonfinite += int(not np.all(np.isfinite(p)))
        max_dev = max(max_dev, float(np.max(np.abs(p - np.asarray(scores[i]["probe"])))))
        q = float(probe_apply(probe_w, f["question"].astype(np.float64)[None, :])[0])
        max_dev_q = max(max_dev_q, abs(q - scores[i]["probe_question_only"]))
    check("recomputed probe scores are finite", nonfinite == 0, f"{nonfinite} traces with non-finite scores")
    check("probe scores recomputed from features", max_dev <= PROBE_TOL, f"max abs diff {max_dev:.2e} (tol {PROBE_TOL})")
    check("question-only scores recomputed from features", max_dev_q <= PROBE_TOL, f"max abs diff {max_dev_q:.2e}")

    # label audit
    src = {}
    agree = both = failed = 0
    no_label = 0
    for i in ids_l:
        r = labels[i]
        for s in r["label_sources"]:
            src[s] = src.get(s, 0) + 1
        for v, sym in zip(r["verdicts"], r["symbolic"]):
            if sym is not None and v["correctness"] is not None:
                both += 1
                agree += int(sym == v["correctness"])
        failed += r["failed_windows"]
        no_label += int(len(r["labels"]) == 0)
    la = a["label_audit"]
    check("label source counts", src == la["label_sources"], f"{src}")
    check("judge vs math-verify agreement", both == la["chunks_both_decide"]
          and abs(agree / both - la["judge_vs_math_verify_agreement"]) <= EXACT, f"{agree} of {both}")
    check("failed windows and traces without a labeled chunk", failed == la["failed_windows"]
          and no_label == la["traces_without_labeled_chunk"], f"failed {failed}, empty {no_label}")

    # point metrics and the primary endpoint
    traces = [{"probe": np.asarray(scores[i]["probe"], float), "labels": np.asarray(scores[i]["labels"], bool),
               "q": scores[i]["probe_question_only"]} for i in ids_l if scores[i]["labels"]]
    pm = point_metrics(traces)
    for k, v in pm.items():
        rep = a["point"].get(k)
        ok = rep is not None and (v == rep if isinstance(v, int) else abs(v - rep) <= EXACT)
        check(f"point {k}", ok, f"recomputed {v}, reported {rep}")
    d_rec = pm["pooled_auc"] - pm["within_auc_pairs"]

    # bootstrap intervals, independent resampling stream
    boot = {}
    worst = 0.0
    for seed in sorted(a["bootstrap"], key=int):
        boot[seed] = bootstrap(traces, n_boot, int(seed))
        for stat, b in boot[seed].items():
            for bound in ("lo", "hi"):
                worst = max(worst, abs(b[bound] - a["bootstrap"][seed][stat][bound]))
    check("bootstrap bounds (independent stream) within tolerance", worst <= BOOT_TOL, f"max bound diff {worst:.4f} (tol {BOOT_TOL})")
    spread = 0.0
    for stat in a["bootstrap"]["0"]:
        for bound in ("lo", "hi"):
            vals = [a["bootstrap"][s][stat][bound] for s in a["bootstrap"]]
            spread = max(spread, max(vals) - min(vals))
    check("reported seeds 0, 1, 2 agree within 0.01 on each bound", spread <= 0.01, f"max spread {spread:.4f}")
    check("n_boot is 10000", a.get("n_boot") == 10000 == n_boot)

    recomputed = {"primary_endpoint": d_rec, "pooled_auc": pm["pooled_auc"], "within_auc_pairs": pm["within_auc_pairs"],
                  "point": pm, "bootstrap_seed0": boot.get("0")}
    return checks, recomputed


CORRUPTIONS = {}


def corruption(name):
    def reg(fn):
        CORRUPTIONS[name] = fn
        return fn
    return reg


def _mixed(data):
    for r in data["scores"]:
        if any(r["labels"]) and not all(r["labels"]):
            return r
    raise RuntimeError("no mixed trace")


@corruption("reorder probe scores within a mixed trace")
def _c1(d):
    r = _mixed(d)
    r["probe"] = r["probe"][::-1]


@corruption("reorder scores.jsonl lines")
def _c2(d):
    d["scores"][0], d["scores"][1] = d["scores"][1], d["scores"][0]


@corruption("change one probe score by 0.05")
def _c3(d):
    r = d["scores"][0]
    r["probe"][0] = min(1.0, r["probe"][0] + 0.05) if r["probe"][0] < 0.95 else r["probe"][0] - 0.05


@corruption("membership: swap a dev trace for cohort trace 23")
def _c4(d):
    old = d["labels"][0]["id"]
    d["labels"][0]["id"] = 23
    d["scores"][0]["id"] = 23
    d["features"][23] = d["features"].pop(old)


@corruption("membership: drop one trace")
def _c5(d):
    i = d["labels"][-1]["id"]
    d["labels"].pop()
    d["scores"].pop()
    d["features"].pop(i)


@corruption("label flip in scores.jsonl")
def _c6(d):
    r = d["scores"][0]
    r["labels"][0] = not r["labels"][0]


@corruption("label flip in labels.jsonl and scores.jsonl together")
def _c7(d):
    d["labels"][0]["labels"][0] = not d["labels"][0]["labels"][0]
    d["scores"][0]["labels"][0] = d["labels"][0]["labels"][0]


@corruption("reported pooled AUC raised by 0.01")
def _c8(d):
    d["analysis"]["point"]["pooled_auc"] += 0.01


@corruption("reported bootstrap lower bound of D lowered by 0.05")
def _c9(d):
    d["analysis"]["bootstrap"]["0"]["pooled_minus_within"]["lo"] -= 0.05


@corruption("feature row perturbed by 0.5 in every dimension")
def _c10(d):
    k = sorted(d["features"])[0]
    f = d["features"][k]["chunks"].astype(np.float32)
    f[0] += 0.5
    d["features"][k]["chunks"] = f.astype(np.float16)


@corruption("first feature rows swapped between two traces")
def _c11(d):
    a, b = sorted(d["features"])[:2]
    fa = d["features"][a]["chunks"].copy()
    fb = d["features"][b]["chunks"].copy()
    fa[0], fb[0] = d["features"][b]["chunks"][0], d["features"][a]["chunks"][0]
    d["features"][a]["chunks"], d["features"][b]["chunks"] = fa, fb


@corruption("question-only feature replaced by another trace's")
def _c12(d):
    a, b = sorted(d["features"])[:2]
    d["features"][a]["question"] = d["features"][b]["question"].copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", choices=["dev", "cohort"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    args = ap.parse_args()

    out_path = os.path.join(PKG, args.out)
    rd = os.path.join(PKG, args.run)
    inputs = {os.path.relpath(p, PKG): sha256(p) for p in
              [os.path.join(rd, "labels.jsonl"), os.path.join(rd, "scores.jsonl"), os.path.join(rd, "analysis.json")]
              + sorted(glob.glob(os.path.join(rd, "features", "*.npz")))}
    inputs[TRACES] = sha256(os.path.join(PKG, TRACES))
    inputs[PROBE] = sha256(PROBE)

    pre = []
    pre.append({"name": "released traces sha256 equals PROTOCOL.md", "ok": inputs[TRACES] == TRACES_SHA, "detail": inputs[TRACES]})
    pre.append({"name": "probe sha256 equals PROTOCOL.md", "ok": inputs[PROBE] == PROBE_SHA, "detail": inputs[PROBE]})
    seal = json.load(open(os.path.join(PKG, "results/freeze.json")))
    drift = [f for f, h in seal["files"].items() if sha256(os.path.join(PKG, f)) != h]
    pre.append({"name": "sealed files unchanged (freeze.json)", "ok": not drift, "detail": f"{len(seal['files'])} files, changed {drift}"})

    released = {int(r["id"]): r for r in read_jsonl(os.path.join(PKG, TRACES))}
    probe_w = load_safetensors(PROBE)
    data = load_inputs(args.run)

    checks, recomputed = run_checks(data, args.split, released, probe_w, args.boot)
    checks = pre + checks

    tests = []
    for name, fn in CORRUPTIONS.items():
        bad = copy.deepcopy(data)
        fn(bad)
        try:
            cchecks, _ = run_checks(bad, args.split, released, probe_w, args.boot)
            failed = [c["name"] for c in cchecks if not c["ok"]]
        except Exception as e:  # a crash on corrupted input also counts as rejection
            failed = [f"raised {type(e).__name__}"]
        tests.append({"name": name, "rejected": bool(failed), "failed_checks": failed[:6]})

    rec = {
        "validator": "validate/validate_run.py",
        "run": args.run,
        "split": args.split,
        "label": "separately implemented local validation",
        "inputs": inputs,
        "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in tests),
        "checks": checks,
        "corruption_tests": tests,
        "recomputed": recomputed,
        "tolerances": {"point_metrics": EXACT, "probe_scores": PROBE_TOL, "bootstrap_bounds": BOOT_TOL},
    }
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"passed": rec["passed"], "failed": [c["name"] for c in checks if not c["ok"]],
                      "not_rejected": [t["name"] for t in tests if not t["rejected"]],
                      "D": recomputed["primary_endpoint"]}, indent=1))


if __name__ == "__main__":
    main()
