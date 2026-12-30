"""Independent validator for the AMENDMENT-4 run layout (all 500 ids in one directory, two analyses).

validate_run.py was written for the 12-trace dev slice: it expects the run to hold exactly the split's ids
and one analysis.json. The sealed runners write all 500 ids, analysis-all.json (S1, every trace) and
analysis-cohort.json (primary endpoint, 486 ids), and AMENDMENT-4 resumes 330 labels from cohort-run-3.
This file checks that layout. It reuses only the validator's own arithmetic (validate_run.py) and imports
no package code (src/, scripts/).

Modes:
  python validate/validate_cohort.py --run results/cohort-run-4 --layout cohort \
      --resume-source results/cohort-run-3 --out results/cohort-run-4-validation.json
  python validate/validate_cohort.py --run results/dev --layout dev --out results/dev-v2-validation.json
  python validate/validate_cohort.py --run results/cohort-run-3 --layout labels-only \
      --out results/cohort-run-3-labels-validation.json

Each planted corruption counts as rejected only when the check it targets fails, not when any check fails.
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

PKG = V.PKG
ALL_IDS = list(range(500))
COHORT_IDS = sorted(set(ALL_IDS) - set(V.DEV_IDS) - set(V.EXPOSED_IDS))
FLOOR_TRACES = 60
FLOOR_PAIRS = 500
NOISY_AGREEMENT = 0.67
FAILED_WINDOW_SHARE = 0.05
# The dev run holds only the 12 dev ids and was analyzed with --subset all.
ANALYSES = {"cohort": {"analysis-all.json": "all", "analysis-cohort.json": "cohort"},
            "dev": {"analysis.json": "all"}, "labels-only": {}}
_BOOT_CACHE = {}


def subset_ids(name, present):
    if name == "all":
        return list(present)
    want = set(COHORT_IDS if name == "cohort" else V.DEV_IDS)
    return [i for i in present if i in want]


def load(run, layout):
    rd = os.path.join(PKG, run)
    data = {"labels": V.read_jsonl(os.path.join(rd, "labels.jsonl")), "label_lines": [], "scores": [],
            "analyses": {}, "features": {}}
    with open(os.path.join(rd, "labels.jsonl"), "rb") as f:
        data["label_lines"] = [ln for ln in f.read().split(b"\n") if ln.strip()]
    if layout == "labels-only":
        return data
    data["scores"] = V.read_jsonl(os.path.join(rd, "scores.jsonl"))
    for name in ANALYSES[layout]:
        with open(os.path.join(rd, name)) as f:
            data["analyses"][name] = json.load(f)
    for p in sorted(glob.glob(os.path.join(rd, "features", "*.npz"))):
        z = np.load(p, allow_pickle=False)
        data["features"][int(os.path.basename(p)[:-4])] = {"chunks": z["chunks"], "question": z["question"]}
    return data


def boot_cached(traces, n_boot, seed):
    h = hashlib.sha256()
    for t in traces:
        h.update(np.asarray(t["probe"], float).tobytes())
        h.update(np.asarray(t["labels"], bool).tobytes())
        h.update(b"|")
    key = (h.hexdigest(), n_boot, seed)
    if key not in _BOOT_CACHE:
        _BOOT_CACHE[key] = V.bootstrap(traces, n_boot, seed)
    return _BOOT_CACHE[key]


def audit(label_rows, keep):
    src, agree, both, failed, windows, empty = {}, 0, 0, 0, 0, 0
    for r in label_rows:
        if keep is not None and r["id"] not in keep:
            continue
        failed += r["failed_windows"]
        windows += len(r["raw_replies"])
        empty += int(len(r["labels"]) == 0)
        for v, sym, s in zip(r["verdicts"], r["symbolic"], r["label_sources"]):
            src[s] = src.get(s, 0) + 1
            if v["result"] is not None and v["correctness"] is not None and sym is not None:
                both += 1
                agree += int(bool(v["correctness"]) == sym)
    return {"label_sources": src, "chunks_both_decide": both, "agreement_count": agree,
            "judge_vs_math_verify_agreement": agree / both if both else float("nan"),
            "failed_windows": failed, "windows": windows, "traces_without_labeled_chunk": empty}


def outcome(point, boot0, aud):
    """PROTOCOL.md Primary endpoint and Analysis plan outcome rules, in their stated order."""
    notes = []
    if aud["judge_vs_math_verify_agreement"] < NOISY_AGREEMENT:
        notes.append("label audit agreement below 0.67: labels too noisy")
        return "inconclusive (labels too noisy)", notes
    if aud["windows"] and aud["failed_windows"] / aud["windows"] > FAILED_WINDOW_SHARE:
        notes.append("failed windows above 5%: report with caveat")
    if point["traces_with_both_classes"] < FLOOR_TRACES or point["within_pairs"] < FLOOR_PAIRS:
        return "inconclusive (floor not met)", notes
    d_lo, d_hi = boot0["pooled_minus_within"]["lo"], boot0["pooled_minus_within"]["hi"]
    w_lo, w_hi = boot0["within_auc_pairs"]["lo"], boot0["within_auc_pairs"]["hi"]
    if w_lo <= 0.5 <= w_hi and d_lo > 0.10:
        return "difficulty-dominated", notes
    if d_lo > 0.05 and w_lo > 0.5:
        return "H1 supported (partial within-trace signal)", notes
    if -0.05 <= d_lo and d_hi <= 0.05:
        return "tie, chunk-level signal intact", notes
    return "inconclusive", notes


def run_checks(data, layout, released, probe_w, n_boot, resume_lines=None):
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    labels = {}
    ids_l = [r["id"] for r in data["labels"]]
    for r in data["labels"]:
        labels.setdefault(r["id"], r)
    check("dev ids rederived from default_rng(291).choice(500, 12)",
          sorted(np.random.default_rng(291).choice(500, 12, replace=False).tolist()) == V.DEV_IDS)
    check("cohort is 486 ids, disjoint from dev and exposed ids", len(COHORT_IDS) == 486
          and not set(COHORT_IDS) & (set(V.DEV_IDS) | set(V.EXPOSED_IDS)))
    check("labels.jsonl ids unique", len(set(ids_l)) == len(ids_l), f"{len(ids_l)} lines, {len(set(ids_l))} unique")
    if layout == "cohort":
        check("labels.jsonl ids are 0..499 in order", ids_l == ALL_IDS, f"{len(ids_l)} ids")
    elif layout == "dev":
        check("labels.jsonl ids equal the dev split", sorted(ids_l) == V.DEV_IDS, f"{ids_l}")
    else:
        check("labels.jsonl ids are 0..n-1 in order", ids_l == list(range(len(ids_l))), f"{len(ids_l)} ids, last {ids_l[-1:]}")

    bad_q = [i for i in ids_l if i not in released or labels[i]["question"] != released[i]["instruction"]
             or labels[i]["answer"] != released[i]["answer"]]
    check("question and reference answer equal the released file", not bad_q, f"mismatched ids {bad_q[:20]}")
    bad_lab = []
    for i in ids_l:
        r = labels[i]
        n = r["n_raw_chunks"]
        exp = V.expected_labels(r)
        if (len(r["verdicts"]) != n or len(r["symbolic"]) != n or len(r["label_sources"]) != n
                or r["labels"] != exp or len(r["merged_chunks"]) != len(exp)):
            bad_lab.append(i)
    check("labels follow from verdicts and math-verify (merge rule)", not bad_lab, f"bad ids {bad_lab[:20]}")
    bad_src = [i for i in ids_l if any(
        (s == "math_verify") != (sym is not None and v["result"] is not None)
        for v, sym, s in zip(labels[i]["verdicts"], labels[i]["symbolic"], labels[i]["label_sources"]))]
    check("label_sources say math_verify exactly where math-verify decided an answered chunk", not bad_src,
          f"bad ids {bad_src[:20]}")

    if resume_lines is not None:
        n = len(resume_lines)
        same = data["label_lines"][:n] == resume_lines
        check(f"first {n} label lines byte-identical to the resume source", same,
              f"{sum(a != b for a, b in zip(data['label_lines'][:n], resume_lines))} differing lines")

    recomputed = {"n_label_rows": len(ids_l), "audit_all": audit(data["labels"], None)}
    if layout == "labels-only":
        lab = recomputed["audit_all"]
        recomputed["positive_labels"] = sum(sum(labels[i]["labels"]) for i in ids_l)
        recomputed["labeled_chunks"] = sum(len(labels[i]["labels"]) for i in ids_l)
        recomputed["mixed_traces"] = sum(1 for i in ids_l if any(labels[i]["labels"]) and not all(labels[i]["labels"]))
        recomputed["cohort_ids_present"] = sum(1 for i in ids_l if i in set(COHORT_IDS))
        check("audit arithmetic consistent", lab["agreement_count"] <= lab["chunks_both_decide"])
        return checks, recomputed

    scores = {r["id"]: r for r in data["scores"]}
    ids_s = [r["id"] for r in data["scores"]]
    check("scores.jsonl ids equal labels.jsonl ids, same order", ids_s == ids_l, f"{len(ids_s)} ids")
    check("feature files equal labels.jsonl ids", sorted(data["features"]) == sorted(ids_l), f"{len(data['features'])} files")
    bad_copy = [i for i in ids_l if i not in scores or scores[i]["labels"] != labels[i]["labels"]]
    check("scores.jsonl labels equal labels.jsonl labels", not bad_copy, f"bad ids {bad_copy[:20]}")
    bad_len = [i for i in ids_l if i in scores and i in data["features"] and not (
        len(scores[i]["probe"]) == len(scores[i]["labels"]) == len(scores[i]["token_lengths"])
        == data["features"][i]["chunks"].shape[0])]
    check("per-trace lengths agree (probe, labels, token_lengths, feature rows)", not bad_len, f"bad ids {bad_len[:20]}")
    bad_mono = [i for i in ids_s if np.any(np.diff(scores[i]["token_lengths"]) <= 0)]
    check("prefix token lengths strictly increase", not bad_mono, f"bad ids {bad_mono[:20]}")

    max_dev = max_q = 0.0
    nonfinite = 0
    for i in ids_l:
        if i not in scores or i not in data["features"]:
            continue
        f = data["features"][i]
        if f["chunks"].shape[0]:
            p = V.probe_apply(probe_w, f["chunks"].astype(np.float64))
            nonfinite += int(not np.all(np.isfinite(p)))
            if len(p) == len(scores[i]["probe"]):
                max_dev = max(max_dev, float(np.max(np.abs(p - np.asarray(scores[i]["probe"], float)))))
            else:
                max_dev = math.inf
        q = float(V.probe_apply(probe_w, f["question"].astype(np.float64)[None, :])[0])
        max_q = max(max_q, abs(q - scores[i]["probe_question_only"]))
    check("recomputed probe scores are finite", nonfinite == 0, f"{nonfinite} traces")
    check("probe scores recomputed from features", max_dev <= V.PROBE_TOL, f"max abs diff {max_dev:.2e} (tol {V.PROBE_TOL})")
    check("question-only scores recomputed from features", max_q <= V.PROBE_TOL, f"max abs diff {max_q:.2e}")

    for name, subset in ANALYSES[layout].items():
        a = data["analyses"][name]
        keep = subset_ids(subset, ids_s)
        check(f"{name}: subset field is {subset}", a.get("subset", subset) == subset, a.get("subset"))
        aud = audit(data["labels"], None if subset == "all" else set(keep))
        la = a["label_audit"]
        check(f"{name}: label source counts", aud["label_sources"] == la["label_sources"], aud["label_sources"])
        check(f"{name}: judge vs math-verify agreement", aud["chunks_both_decide"] == la["chunks_both_decide"]
              and abs(aud["judge_vs_math_verify_agreement"] - la["judge_vs_math_verify_agreement"]) <= V.EXACT,
              f"{aud['agreement_count']} of {aud['chunks_both_decide']}")
        check(f"{name}: failed windows, windows, traces without a labeled chunk",
              aud["failed_windows"] == la["failed_windows"] and aud["windows"] == la.get("windows", aud["windows"])
              and aud["traces_without_labeled_chunk"] == la["traces_without_labeled_chunk"],
              f"failed {aud['failed_windows']} of {aud['windows']}, empty {aud['traces_without_labeled_chunk']}")
        traces = [{"probe": np.asarray(scores[i]["probe"], float), "labels": np.asarray(scores[i]["labels"], bool),
                   "q": scores[i]["probe_question_only"]} for i in keep if scores[i]["labels"]]
        pm = V.point_metrics(traces)
        for k, v in pm.items():
            rep = a["point"].get(k)
            ok = rep is not None and (v == rep if isinstance(v, int) else abs(v - rep) <= V.EXACT)
            check(f"{name}: point {k}", ok, f"recomputed {v}, reported {rep}")
        worst, boots = 0.0, {}
        for seed in sorted(a["bootstrap"], key=int):
            boots[seed] = boot_cached(traces, n_boot, int(seed))
            for stat, b in boots[seed].items():
                for bound in ("lo", "hi"):
                    worst = max(worst, abs(b[bound] - a["bootstrap"][seed][stat][bound]))
        check(f"{name}: bootstrap bounds (independent stream) within tolerance", worst <= V.BOOT_TOL,
              f"max bound diff {worst:.4f} (tol {V.BOOT_TOL})")
        spread = max(max(a["bootstrap"][s][st][b] for s in a["bootstrap"]) - min(a["bootstrap"][s][st][b] for s in a["bootstrap"])
                     for st in a["bootstrap"]["0"] for b in ("lo", "hi"))
        check(f"{name}: reported seeds agree within 0.01 on each bound", spread <= 0.01 and sorted(a["bootstrap"]) == ["0", "1", "2"],
              f"max spread {spread:.4f}")
        check(f"{name}: n_boot is 10000", a.get("n_boot") == 10000 == n_boot)
        res, notes = outcome(pm, a["bootstrap"]["0"], aud)
        recomputed[name] = {"point": pm, "D": pm["pooled_auc"] - pm["within_auc_pairs"], "bootstrap_seed0_reported": a["bootstrap"]["0"],
                            "bootstrap_seed0_validator": boots.get("0"), "label_audit": aud,
                            "outcome_rule": res, "outcome_notes": notes}
    primary = "analysis-cohort.json" if layout == "cohort" else "analysis.json"
    recomputed["primary_endpoint"] = recomputed[primary]["D"]
    recomputed["primary_source"] = primary
    return checks, recomputed


CORR = []


def corruption(name, targets):
    def reg(fn):
        CORR.append((name, targets, fn))
        return fn
    return reg


def _mixed(d):
    return next(r for r in d["scores"] if any(r["labels"]) and not all(r["labels"]))


def _first_cohort_score(d):
    return next(r for r in d["scores"] if r["id"] in set(COHORT_IDS) and r["labels"]) if any(
        r["id"] in set(COHORT_IDS) for r in d["scores"]) else next(r for r in d["scores"] if r["labels"])


@corruption("reorder probe scores within a mixed trace", ["probe scores recomputed from features"])
def _c1(d):
    r = _mixed(d)
    r["probe"] = r["probe"][::-1]


@corruption("reorder scores.jsonl lines", ["scores.jsonl ids equal labels.jsonl ids, same order"])
def _c2(d):
    d["scores"][0], d["scores"][1] = d["scores"][1], d["scores"][0]


@corruption("change one probe score by 0.05", ["probe scores recomputed from features"])
def _c3(d):
    r = _first_cohort_score(d)
    r["probe"][0] = r["probe"][0] + 0.05 if r["probe"][0] < 0.95 else r["probe"][0] - 0.05


@corruption("membership: replace one trace id with 500 (not in MATH-500)", ["labels.jsonl ids", "question and reference answer"])
def _c4(d):
    old = d["labels"][-1]["id"]
    d["labels"][-1]["id"] = 500
    d["scores"][-1]["id"] = 500
    d["features"][500] = d["features"].pop(old)


@corruption("membership: drop one trace", ["labels.jsonl ids"])
def _c5(d):
    i = d["labels"][-1]["id"]
    d["labels"].pop()
    d["scores"].pop()
    d["features"].pop(i)


@corruption("membership: reported subset analysis computed over every trace", ["point n_traces"])
def _c6(d):
    name = [n for n in d["analyses"]][-1]
    traces = [{"probe": np.asarray(r["probe"], float), "labels": np.asarray(r["labels"], bool), "q": r["probe_question_only"]}
              for r in d["scores"] if r["labels"]]
    if len(traces) == d["analyses"][name]["point"]["n_traces"]:  # single-analysis layout: add one foreign trace
        traces.append({"probe": np.array([0.9, 0.1]), "labels": np.array([True, False]), "q": 0.5})
    d["analyses"][name]["point"] = V.point_metrics(traces)


@corruption("label flip in scores.jsonl", ["scores.jsonl labels equal labels.jsonl labels"])
def _c7(d):
    r = _first_cohort_score(d)
    r["labels"][0] = not r["labels"][0]


@corruption("label flip in labels.jsonl and scores.jsonl together", ["labels follow from verdicts"])
def _c8(d):
    i = _first_cohort_score(d)["id"]
    lr = next(r for r in d["labels"] if r["id"] == i)
    lr["labels"][0] = not lr["labels"][0]
    next(r for r in d["scores"] if r["id"] == i)["labels"][0] = lr["labels"][0]


@corruption("reported pooled AUC raised by 0.01", ["point pooled_auc"])
def _c9(d):
    for a in d["analyses"].values():
        a["point"]["pooled_auc"] += 0.01


@corruption("reported bootstrap lower bound of D lowered by 0.05", ["bootstrap bounds"])
def _c10(d):
    for a in d["analyses"].values():
        a["bootstrap"]["0"]["pooled_minus_within"]["lo"] -= 0.05


@corruption("feature row perturbed by 0.5 in every dimension", ["probe scores recomputed from features"])
def _c11(d):
    k = next(i for i in sorted(d["features"]) if d["features"][i]["chunks"].shape[0])
    f = d["features"][k]["chunks"].astype(np.float32)
    f[0] += 0.5
    d["features"][k]["chunks"] = f.astype(np.float16)


@corruption("question-only feature replaced by another trace's", ["question-only scores recomputed"])
def _c12(d):
    a, b = sorted(d["features"])[:2]
    d["features"][a]["question"] = d["features"][b]["question"].copy()


@corruption("label_sources edited to claim the judge decided a math-verify chunk", ["label_sources say math_verify", "label source counts"])
def _c13(d):
    for r in d["labels"]:
        if "math_verify" in r["label_sources"]:
            r["label_sources"][r["label_sources"].index("math_verify")] = "judge"
            return


LABEL_ONLY = {"label_sources edited to claim the judge decided a math-verify chunk"}


def _labels_only_extra():
    out = []

    def reorder(d):
        d["labels"][0], d["labels"][1] = d["labels"][1], d["labels"][0]

    def flip(d):
        r = next(r for r in d["labels"] if r["labels"])
        r["labels"][0] = not r["labels"][0]

    def dup(d):
        d["labels"][-1]["id"] = d["labels"][-2]["id"]

    def drop(d):
        d["labels"].pop(5)

    def symbolic(d):
        r = next(r for r in d["labels"] if any(s is not None for s in r["symbolic"]))
        j = next(j for j, s in enumerate(r["symbolic"]) if s is not None)
        r["symbolic"][j] = not r["symbolic"][j]

    out += [("reorder labels.jsonl lines", ["labels.jsonl ids are 0..n-1"], reorder),
            ("label flip in labels.jsonl", ["labels follow from verdicts"], flip),
            ("membership: duplicate an id", ["labels.jsonl ids unique"], dup),
            ("membership: drop a middle trace", ["labels.jsonl ids are 0..n-1"], drop),
            ("math-verify verdict changed (score change)", ["labels follow from verdicts"], symbolic)]
    return out


def _resume_corruption():
    def edit(d):
        d["label_lines"][3] = d["label_lines"][3].replace(b'"failed_windows": 0', b'"failed_windows": 1', 1) \
            if b'"failed_windows": 0' in d["label_lines"][3] else d["label_lines"][3] + b" "
    return ("resumed label line edited", ["byte-identical to the resume source"], edit)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--layout", choices=["cohort", "dev", "labels-only"], required=True)
    ap.add_argument("--resume-source")
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args()
    out_path = os.path.join(PKG, a.out)
    if os.path.exists(out_path):
        print(f"refusing: {a.out} exists (a validation record is never edited)")
        return 4
    rd = os.path.join(PKG, a.run)
    files = [os.path.join(rd, "labels.jsonl")]
    if a.layout != "labels-only":
        files += [os.path.join(rd, "scores.jsonl")] + [os.path.join(rd, n) for n in ANALYSES[a.layout]]
        files += sorted(glob.glob(os.path.join(rd, "features", "*.npz")))
    resume_lines = None
    if a.resume_source:
        src = os.path.join(PKG, a.resume_source, "labels.jsonl")
        files.append(src)
        with open(src, "rb") as f:
            resume_lines = [ln for ln in f.read().split(b"\n") if ln.strip()]
    inputs = {os.path.relpath(p, PKG): V.sha256(p) for p in files}
    inputs[V.TRACES] = V.sha256(os.path.join(PKG, V.TRACES))
    inputs[V.PROBE] = V.sha256(V.PROBE)
    pre = [{"name": "released traces sha256 equals PROTOCOL.md", "ok": inputs[V.TRACES] == V.TRACES_SHA, "detail": inputs[V.TRACES]},
           {"name": "probe sha256 equals PROTOCOL.md", "ok": inputs[V.PROBE] == V.PROBE_SHA, "detail": inputs[V.PROBE]}]
    for seal in ("results/freeze.json", "results/freeze-amendment-4.json"):
        if os.path.exists(os.path.join(PKG, seal)):
            files_s = json.load(open(os.path.join(PKG, seal)))["files"]
            drift = [f for f, h in files_s.items() if V.sha256(os.path.join(PKG, f)) != h]
            pre.append({"name": f"sealed files unchanged ({seal})", "ok": not drift, "detail": f"{len(files_s)} files, changed {drift}"})
    if a.resume_source:
        rf = os.path.join(rd, "resumed-from.json")
        rec = json.load(open(rf)) if os.path.exists(rf) else {}
        pre.append({"name": "resumed-from.json present and its sha256 matches the source", "ok": bool(rec) and
                    inputs[os.path.relpath(os.path.join(PKG, a.resume_source, "labels.jsonl"), PKG)] in json.dumps(rec),
                    "detail": json.dumps(rec)[:300]})

    released = {int(r["id"]): r for r in V.read_jsonl(os.path.join(PKG, V.TRACES))}
    probe_w = V.load_safetensors(V.PROBE) if a.layout != "labels-only" else None
    data = load(a.run, a.layout)
    checks, recomputed = run_checks(data, a.layout, released, probe_w, a.boot, resume_lines)
    checks = pre + checks

    if a.layout == "labels-only":
        plan = [c for c in CORR if c[0] in LABEL_ONLY] + _labels_only_extra()
    else:
        plan = list(CORR)
    if resume_lines is not None:
        plan.append(_resume_corruption())
    tests = []
    for name, targets, fn in plan:
        bad = copy.deepcopy(data)
        fn(bad)
        try:
            cc, _ = run_checks(bad, a.layout, released, probe_w, a.boot, resume_lines)
            failed = [c["name"] for c in cc if not c["ok"]]
        except Exception as e:  # noqa: BLE001  a crash is recorded, but only a targeted check failing counts
            failed = [f"raised {type(e).__name__}: {e}"[:200]]
        hit = any(t in f for f in failed for t in targets)
        tests.append({"name": name, "rejected": hit, "targeted_checks": targets, "failed_checks": failed[:8]})

    rec = {"validator": "validate/validate_cohort.py", "run": a.run, "layout": a.layout,
           "label": "separately implemented local validation", "inputs": inputs,
           "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in tests),
           "checks": checks, "corruption_tests": tests, "recomputed": recomputed,
           "tolerances": {"point_metrics": V.EXACT, "probe_scores": V.PROBE_TOL, "bootstrap_bounds": V.BOOT_TOL}}
    if a.layout == "labels-only":
        rec["recomputed"]["primary_endpoint"] = None
        rec["scope"] = "labels only: the run stopped before scoring, so no probe score, metric or endpoint exists to recompute"
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1, default=float)
    print(json.dumps({"passed": rec["passed"], "checks": len(checks), "failed": [c["name"] for c in checks if not c["ok"]],
                      "corruptions": len(tests), "not_rejected": [t["name"] for t in tests if not t["rejected"]],
                      "primary_endpoint": rec["recomputed"].get("primary_endpoint")}, indent=1))
    return 0 if rec["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
