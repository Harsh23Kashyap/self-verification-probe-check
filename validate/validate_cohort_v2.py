"""Second implementation for a sealed cohort run in the AMENDMENT-5 layout (cohort-run-4).

Written from PROTOCOL.md, AMENDMENT-4.md, AMENDMENT-5.md, the paper's metric definitions and the raw
outputs. It imports only validate_run.py (validator arithmetic in validate/), never src/ or scripts/.
validate_cohort.py stays unchanged because two passing records name it. Differences from it:

- Membership. PROTOCOL.md says traces with no labeled chunk "drop out by construction". scores.jsonl and
  features/ must hold exactly the traces with at least one labeled chunk, in labels.jsonl order; the ids
  left out must be exactly the unlabeled traces; in every analysis n_traces plus the unlabeled count must
  equal the subset size (500 or 486). validate_cohort.py required every labels.jsonl id to be scored, so
  it would have failed a correct run.
- AMENDMENT-5 resume in place: the first 339 label lines must be byte-identical to the parked copy and
  must hash to the parked sha256 and byte length written in AMENDMENT-5.md.
- Seals: freeze.json, freeze-amendment-4.json and freeze-amendment-5.json.
- Bootstrap: recomputed on the reported resampling streams (0, 1, 2) and on three streams the producer
  never used; both must fall within 0.02 of every reported bound.
- accuracy_at_0.5 accepts either tie rule at exactly 0.5 and reports how many scores sit there.

A planted corruption counts as rejected only when a check it targets fails.

  python validate/validate_cohort_v2.py --run results/cohort-run-4 --layout cohort \
      --resume-source results/cohort-run-3 --parked results/cohort-run-4.parked-labels.jsonl \
      --run-record results/cohort-run-4.run-record.json --out results/cohort-run-4-validation.json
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
SEALS = ("results/freeze.json", "results/freeze-amendment-4.json", "results/freeze-amendment-5.json")
PARKED_SHA = "2c5280fdfcf25db671692a0d483c5ff0d075fe333a8949df12934a27fbbb3206"
PARKED_BYTES = 6234254
PARKED_LINES = 339
UNUSED_STREAM = 1_000_003
STATS = ("pooled_auc", "within_auc_pairs", "pooled_minus_within", "within_minus_position")
ANALYSES = {"cohort": {"analysis-all.json": "all", "analysis-cohort.json": "cohort"},
            "dev": {"analysis.json": "all"}}
_BOOT_CACHE = {}


def subset_ids(layout, subset):
    if subset == "cohort":
        return COHORT_IDS
    return ALL_IDS if layout == "cohort" else V.DEV_IDS


def load(run, layout):
    rd = os.path.join(PKG, run)
    with open(os.path.join(rd, "labels.jsonl"), "rb") as f:
        lines = [ln for ln in f.read().split(b"\n") if ln.strip()]
    data = {"labels": [json.loads(ln) for ln in lines], "label_lines": lines,
            "scores": V.read_jsonl(os.path.join(rd, "scores.jsonl")), "analyses": {}, "features": {}}
    for name in ANALYSES[layout]:
        with open(os.path.join(rd, name)) as f:
            data["analyses"][name] = json.load(f)
    for p in sorted(glob.glob(os.path.join(rd, "features", "*.npz"))):
        z = np.load(p, allow_pickle=False)
        data["features"][int(os.path.basename(p)[:-4])] = {"chunks": z["chunks"], "question": z["question"]}
    return data


def boot_cached(traces, n_boot, stream):
    h = hashlib.sha256()
    for t in traces:
        h.update(np.asarray(t["probe"], float).tobytes())
        h.update(np.asarray(t["labels"], bool).tobytes())
        h.update(b"|")
    key = (h.hexdigest(), n_boot, stream)
    if key not in _BOOT_CACHE:
        _BOOT_CACHE[key] = V.bootstrap(traces, n_boot, stream)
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
    """PROTOCOL.md outcome rules: noisy-label rule, then (a) floor, (b) to (e) in their stated order."""
    notes = []
    if not aud["judge_vs_math_verify_agreement"] >= NOISY_AGREEMENT:
        return "inconclusive (labels too noisy)", ["label audit agreement below 0.67"]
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


def run_checks(data, layout, released, probe_w, n_boot, resume=None, parked=None, do_boot=True):
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    ids_l = [r["id"] for r in data["labels"]]
    labels = {}
    for r in data["labels"]:
        labels.setdefault(r["id"], r)
    check("dev ids rederived from default_rng(291).choice(500, 12)",
          sorted(np.random.default_rng(291).choice(500, 12, replace=False).tolist()) == V.DEV_IDS)
    check("cohort is 486 ids, disjoint from dev and exposed ids", len(COHORT_IDS) == 486
          and not set(COHORT_IDS) & (set(V.DEV_IDS) | set(V.EXPOSED_IDS)))
    check("labels.jsonl ids unique", len(set(ids_l)) == len(ids_l), f"{len(ids_l)} lines, {len(set(ids_l))} unique")
    if layout == "cohort":
        check("labels.jsonl ids are 0..499 in order", ids_l == ALL_IDS, f"{len(ids_l)} ids")
    else:
        check("labels.jsonl ids equal the dev split", sorted(ids_l) == V.DEV_IDS, f"{ids_l}")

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

    if resume is not None:
        n = len(resume)
        check(f"first {n} label lines byte-identical to the resume source", data["label_lines"][:n] == resume,
              f"{sum(x != y for x, y in zip(data['label_lines'][:n], resume))} differing lines")
    if parked is not None:
        n = len(parked["lines"])
        check(f"first {n} label lines byte-identical to the parked copy", data["label_lines"][:n] == parked["lines"],
              f"{sum(x != y for x, y in zip(data['label_lines'][:n], parked['lines']))} differing lines")
        prefix = b"\n".join(data["label_lines"][:parked["n_lines"]]) + b"\n"
        got = hashlib.sha256(prefix).hexdigest()
        check("parked prefix of labels.jsonl hashes to the AMENDMENT-5 sha256 and byte length",
              got == parked["sha256"] and len(prefix) == parked["bytes"], f"{got}, {len(prefix)} bytes")

    unlabeled = [i for i in ids_l if not labels[i]["labels"]]
    labeled = [i for i in ids_l if labels[i]["labels"]]
    recomputed = {"n_label_rows": len(ids_l), "traces_without_labeled_chunk": len(unlabeled),
                  "unlabeled_cohort_traces": sum(1 for i in unlabeled if i in set(COHORT_IDS))}

    scores = {r["id"]: r for r in data["scores"]}
    ids_s = [r["id"] for r in data["scores"]]
    check("scores.jsonl ids equal the labeled ids of labels.jsonl, same order", ids_s == labeled,
          f"{len(ids_s)} scored, {len(labeled)} labeled")
    check("traces missing from scores.jsonl are exactly the traces without a labeled chunk",
          sorted(set(ids_l) - set(ids_s)) == sorted(unlabeled) and not set(ids_s) - set(ids_l),
          f"{len(unlabeled)} unlabeled, {len(set(ids_l) - set(ids_s))} unscored")
    check("feature files equal the labeled ids", sorted(data["features"]) == sorted(labeled),
          f"{len(data['features'])} files, {len(labeled)} labeled")
    bad_copy = [i for i in ids_s if i not in labels or scores[i]["labels"] != labels[i]["labels"]]
    check("scores.jsonl labels equal labels.jsonl labels", not bad_copy, f"bad ids {bad_copy[:20]}")
    bad_len = [i for i in ids_s if i not in data["features"] or not (
        len(scores[i]["probe"]) == len(scores[i]["labels"]) == len(scores[i]["token_lengths"])
        == data["features"][i]["chunks"].shape[0])]
    check("per-trace lengths agree (probe, labels, token_lengths, feature rows)", not bad_len, f"bad ids {bad_len[:20]}")
    bad_mono = [i for i in ids_s if np.any(np.diff(scores[i]["token_lengths"]) <= 0)]
    check("prefix token lengths strictly increase", not bad_mono, f"bad ids {bad_mono[:20]}")

    max_dev = max_q = 0.0
    nonfinite = 0
    for i in ids_s:
        if i not in data["features"]:
            continue
        f = data["features"][i]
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
        want = set(subset_ids(layout, subset))
        keep = [i for i in ids_s if i in want]
        check(f"{name}: subset field is {subset}", a.get("subset") == subset, a.get("subset"))
        aud = audit(data["labels"], None if subset == "all" else want)
        la = a["label_audit"]
        check(f"{name}: label source counts", aud["label_sources"] == la["label_sources"], aud["label_sources"])
        check(f"{name}: judge vs math-verify agreement", aud["chunks_both_decide"] == la["chunks_both_decide"]
              and abs(aud["judge_vs_math_verify_agreement"] - la["judge_vs_math_verify_agreement"]) <= V.EXACT,
              f"{aud['agreement_count']} of {aud['chunks_both_decide']}")
        check(f"{name}: failed windows, windows, traces without a labeled chunk",
              aud["failed_windows"] == la["failed_windows"] and aud["windows"] == la["windows"]
              and aud["traces_without_labeled_chunk"] == la["traces_without_labeled_chunk"],
              f"failed {aud['failed_windows']} of {aud['windows']}, empty {aud['traces_without_labeled_chunk']}")
        check(f"{name}: n_traces plus traces without a labeled chunk equals the subset size {len(want)}",
              a["point"].get("n_traces", -1) + la.get("traces_without_labeled_chunk", -1) == len(want) == len(keep)
              + aud["traces_without_labeled_chunk"],
              f"{a['point'].get('n_traces')} + {la.get('traces_without_labeled_chunk')} vs {len(want)}")
        traces = [{"probe": np.asarray(scores[i]["probe"], float), "labels": np.asarray(scores[i]["labels"], bool),
                   "q": scores[i]["probe_question_only"]} for i in keep if scores[i]["labels"]]
        pm = V.point_metrics(traces)
        s_all = np.concatenate([t["probe"] for t in traces])
        y_all = np.concatenate([t["labels"] for t in traces])
        at_half = int(np.sum(s_all == 0.5))
        for k, v in pm.items():
            rep = a["point"].get(k)
            if k == "accuracy_at_0.5":
                alt = float(np.mean((s_all > 0.5) == y_all))
                ok = rep is not None and min(abs(v - rep), abs(alt - rep)) <= V.EXACT
                check(f"{name}: point {k}", ok, f"recomputed {v} (>= 0.5) or {alt} (> 0.5), reported {rep}, "
                      f"{at_half} scores exactly 0.5")
                continue
            ok = rep is not None and (v == rep if isinstance(v, int) else abs(v - rep) <= V.EXACT)
            check(f"{name}: point {k}", ok, f"recomputed {v}, reported {rep}")
        rb = a.get("bootstrap", {})
        check(f"{name}: bootstrap reports streams 0, 1, 2 with the four PROTOCOL.md statistics",
              sorted(rb) == ["0", "1", "2"] and all(sorted(rb[s]) == sorted(STATS) for s in rb), sorted(rb))
        check(f"{name}: n_boot is 10000", a.get("n_boot") == 10000 == n_boot, a.get("n_boot"))
        if rb:
            spread = max(max(rb[s][st][b] for s in rb) - min(rb[s][st][b] for s in rb)
                         for st in STATS if all(st in rb[s] for s in rb) for b in ("lo", "hi"))
            check(f"{name}: reported streams agree within 0.01 on each bound", spread <= 0.01, f"max spread {spread:.4f}")
        boots, fresh = {}, {}
        if do_boot and rb:
            worst_same = worst_new = 0.0
            for s in sorted(rb, key=int):
                boots[s] = boot_cached(traces, n_boot, int(s))
                fresh[s] = boot_cached(traces, n_boot, UNUSED_STREAM + int(s))
                for st in STATS:
                    for b in ("lo", "hi"):
                        rep = rb[s].get(st, {}).get(b, math.nan)
                        worst_same = max(worst_same, abs(boots[s][st][b] - rep))
                        worst_new = max(worst_new, abs(fresh[s][st][b] - rep))
            check(f"{name}: bootstrap bounds recomputed on the reported streams within 0.02", worst_same <= V.BOOT_TOL,
                  f"max bound diff {worst_same:.4f}")
            check(f"{name}: bootstrap bounds on three unused streams within 0.02", worst_new <= V.BOOT_TOL,
                  f"max bound diff {worst_new:.4f}")
        res, notes = outcome(pm, rb["0"], aud) if "0" in rb else ("no bootstrap reported", [])
        recomputed[name] = {"point": pm, "D": pm["pooled_auc"] - pm["within_auc_pairs"], "label_audit": aud,
                            "bootstrap_stream0_reported": rb.get("0"), "bootstrap_stream0_validator": boots.get("0"),
                            "bootstrap_unused_streams_validator": fresh, "scores_exactly_half": at_half,
                            "outcome_rule": res, "outcome_notes": notes}
    primary = "analysis-cohort.json" if layout == "cohort" else "analysis.json"
    recomputed["primary_endpoint"] = recomputed[primary]["D"]
    recomputed["primary_source"] = primary
    return checks, recomputed


CORR = []


def corruption(name, targets, boot=False):
    def reg(fn):
        CORR.append((name, targets, fn, boot))
        return fn
    return reg


def _mixed(d):
    return next(r for r in d["scores"] if any(r["labels"]) and not all(r["labels"]))


def _first_cohort_score(d):
    rows = [r for r in d["scores"] if r["labels"]]
    return next((r for r in rows if r["id"] in set(COHORT_IDS)), rows[0])


@corruption("reorder probe scores within a mixed trace", ["probe scores recomputed from features"])
def _c1(d):
    r = _mixed(d)
    r["probe"] = r["probe"][::-1]


@corruption("reorder scores.jsonl lines", ["scores.jsonl ids equal the labeled ids"])
def _c2(d):
    d["scores"][0], d["scores"][1] = d["scores"][1], d["scores"][0]


@corruption("reorder labels.jsonl lines", ["labels.jsonl ids"])
def _c3(d):
    for key in ("labels", "label_lines"):
        d[key][0], d[key][1] = d[key][1], d[key][0]


@corruption("change one probe score by 0.05", ["probe scores recomputed from features"])
def _c4(d):
    r = _first_cohort_score(d)
    r["probe"][0] = r["probe"][0] + 0.05 if r["probe"][0] < 0.95 else r["probe"][0] - 0.05


@corruption("membership: replace one trace id with 500 (not in MATH-500)", ["labels.jsonl ids", "question and reference answer"])
def _c5(d):
    old = d["labels"][-1]["id"]
    d["labels"][-1]["id"] = 500
    for r in d["scores"]:
        if r["id"] == old:
            r["id"] = 500
    if old in d["features"]:
        d["features"][500] = d["features"].pop(old)


@corruption("membership: drop one scored trace", ["scores.jsonl ids equal the labeled ids", "feature files"])
def _c6(d):
    i = d["scores"].pop()["id"]
    d["features"].pop(i, None)


@corruption("membership: score line added for a trace without a labeled chunk",
            ["scores.jsonl ids equal the labeled ids", "traces missing from scores.jsonl"])
def _c7(d):
    empty = [r for r in d["labels"] if not r["labels"]]
    if empty:
        d["scores"].append({"id": empty[0]["id"], "labels": [], "probe": [], "token_lengths": [], "probe_question_only": 0.5})
    else:  # no unlabeled trace in this run: empty one trace's labels but keep its score line
        r = d["labels"][0]
        r["labels"], r["merged_chunks"] = [], []


@corruption("membership: cohort analysis computed over every scored trace", ["point n_traces"])
def _c8(d):
    name = list(d["analyses"])[-1]
    traces = [{"probe": np.asarray(r["probe"], float), "labels": np.asarray(r["labels"], bool), "q": r["probe_question_only"]}
              for r in d["scores"] if r["labels"]]
    if len(traces) == d["analyses"][name]["point"]["n_traces"]:  # single-analysis layout: add one foreign trace
        traces.append({"probe": np.array([0.9, 0.1]), "labels": np.array([True, False]), "q": 0.5})
    d["analyses"][name]["point"] = V.point_metrics(traces)


@corruption("label flip in scores.jsonl", ["scores.jsonl labels equal labels.jsonl labels"])
def _c9(d):
    r = _first_cohort_score(d)
    r["labels"][0] = not r["labels"][0]


@corruption("label flip in labels.jsonl and scores.jsonl together", ["labels follow from verdicts"])
def _c10(d):
    i = _first_cohort_score(d)["id"]
    lr = next(r for r in d["labels"] if r["id"] == i)
    lr["labels"][0] = not lr["labels"][0]
    next(r for r in d["scores"] if r["id"] == i)["labels"][0] = lr["labels"][0]


@corruption("math-verify verdict changed on one chunk", ["labels follow from verdicts"])
def _c11(d):
    r = next(r for r in d["labels"] if any(s is not None for s in r["symbolic"]))
    j = next(j for j, s in enumerate(r["symbolic"]) if s is not None)
    r["symbolic"][j] = not r["symbolic"][j]


@corruption("reported pooled AUC raised by 0.01", ["point pooled_auc"])
def _c12(d):
    for a in d["analyses"].values():
        a["point"]["pooled_auc"] += 0.01


@corruption("reported within-trace pair count changed by one", ["point within_pairs"])
def _c13(d):
    for a in d["analyses"].values():
        a["point"]["within_pairs"] += 1


@corruption("reported count of traces without a labeled chunk lowered by one", ["traces without a labeled chunk"])
def _c14(d):
    for a in d["analyses"].values():
        a["label_audit"]["traces_without_labeled_chunk"] -= 1


@corruption("reported bootstrap lower bound of D lowered by 0.05", ["bootstrap bounds recomputed"], boot=True)
def _c15(d):
    for a in d["analyses"].values():
        a["bootstrap"]["0"]["pooled_minus_within"]["lo"] -= 0.05


@corruption("reported stream 2 upper bound of within-trace AUC raised by 0.015", ["reported streams agree"])
def _c16(d):
    for a in d["analyses"].values():
        a["bootstrap"]["2"]["within_auc_pairs"]["hi"] += 0.015


@corruption("feature row perturbed by 0.5 in every dimension", ["probe scores recomputed from features"])
def _c17(d):
    k = next(i for i in sorted(d["features"]) if d["features"][i]["chunks"].shape[0])
    f = d["features"][k]["chunks"].astype(np.float32)
    f[0] += 0.5
    d["features"][k]["chunks"] = f.astype(np.float16)


@corruption("question-only feature replaced by another trace's", ["question-only scores recomputed"])
def _c18(d):
    a, b = sorted(d["features"])[:2]
    d["features"][a]["question"] = d["features"][b]["question"].copy()


@corruption("label_sources edited to claim the judge decided a math-verify chunk",
            ["label_sources say math_verify", "label source counts"])
def _c19(d):
    for r in d["labels"]:
        if "math_verify" in r["label_sources"]:
            r["label_sources"][r["label_sources"].index("math_verify")] = "judge"
            return


def _line_edit(lines, k):
    ln = lines[k]
    return ln.replace(b'"failed_windows": 0', b'"failed_windows": 1', 1) if b'"failed_windows": 0' in ln else ln + b" "


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--layout", choices=["cohort", "dev"], required=True)
    ap.add_argument("--resume-source")
    ap.add_argument("--parked")
    ap.add_argument("--parked-sha256", default=PARKED_SHA)
    ap.add_argument("--parked-bytes", type=int, default=PARKED_BYTES)
    ap.add_argument("--run-record")
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args()
    out_path = os.path.join(PKG, a.out)
    if os.path.exists(out_path):
        print(f"refusing: {a.out} exists (a validation record is never edited)")
        return 4
    rd = os.path.join(PKG, a.run)
    files = [os.path.join(rd, "labels.jsonl"), os.path.join(rd, "scores.jsonl")]
    files += [os.path.join(rd, n) for n in ANALYSES[a.layout]] + sorted(glob.glob(os.path.join(rd, "features", "*.npz")))
    files += [os.path.abspath(__file__), os.path.join(PKG, "validate", "validate_run.py")]
    resume = parked = None
    if a.resume_source:
        src = os.path.join(PKG, a.resume_source, "labels.jsonl")
        files.append(src)
        with open(src, "rb") as f:
            resume = [ln for ln in f.read().split(b"\n") if ln.strip()]
    if a.parked:
        pth = os.path.join(PKG, a.parked)
        files.append(pth)
        with open(pth, "rb") as f:
            plines = [ln for ln in f.read().split(b"\n") if ln.strip()]
        parked = {"lines": plines, "n_lines": len(plines), "sha256": a.parked_sha256, "bytes": a.parked_bytes}
    inputs = {os.path.relpath(p, PKG): V.sha256(p) for p in files}
    inputs[V.TRACES] = V.sha256(os.path.join(PKG, V.TRACES))
    inputs[V.PROBE] = V.sha256(V.PROBE)
    pre = [{"name": "released traces sha256 equals PROTOCOL.md", "ok": inputs[V.TRACES] == V.TRACES_SHA, "detail": inputs[V.TRACES]},
           {"name": "probe sha256 equals PROTOCOL.md", "ok": inputs[V.PROBE] == V.PROBE_SHA, "detail": inputs[V.PROBE]}]
    for seal in SEALS:
        if not os.path.exists(os.path.join(PKG, seal)):
            pre.append({"name": f"seal present ({seal})", "ok": False, "detail": "missing"})
            continue
        with open(os.path.join(PKG, seal)) as f:
            sealed = json.load(f)["files"]
        drift = [p for p, h in sealed.items() if V.sha256(os.path.join(PKG, p)) != h]
        pre.append({"name": f"sealed files unchanged ({seal})", "ok": not drift, "detail": f"{len(sealed)} files, changed {drift}"})
    if a.resume_source:
        with open(os.path.join(rd, "resumed-from.json")) as f:
            rec = json.load(f)
        want = inputs[os.path.relpath(os.path.join(PKG, a.resume_source, "labels.jsonl"), PKG)]
        pre.append({"name": "resumed-from.json names the resume source sha256 and its line count",
                    "ok": rec.get("sha256_source") == want == rec.get("sha256_copy") and rec.get("traces") == len(resume),
                    "detail": f"{rec.get('sha256_source')}, {rec.get('traces')} traces"})
    if a.parked:
        rp = os.path.join(rd, "resumed-in-place.json")
        rec = json.load(open(rp)) if os.path.exists(rp) else {}
        pre.append({"name": "resumed-in-place.json matches the parked copy (sha256, bytes, lines)",
                    "ok": rec.get("parked_sha256") == rec.get("copy_sha256") == a.parked_sha256 == inputs[os.path.relpath(pth, PKG)]
                    and rec.get("parked_bytes") == a.parked_bytes == os.path.getsize(pth) and rec.get("parked_lines") == len(plines),
                    "detail": json.dumps({k: rec.get(k) for k in ("parked_lines", "parked_bytes", "parked_sha256")})})
    if a.run_record:
        with open(os.path.join(PKG, a.run_record)) as f:
            rr = json.load(f)
        pre.append({"name": "run record shows exit 0", "ok": rr.get("exit_code") == 0, "detail": f"exit {rr.get('exit_code')}"})

    released = {int(r["id"]): r for r in V.read_jsonl(os.path.join(PKG, V.TRACES))}
    probe_w = V.load_safetensors(V.PROBE)
    data = load(a.run, a.layout)
    checks, recomputed = run_checks(data, a.layout, released, probe_w, a.boot, resume, parked)
    checks = pre + checks

    plan = list(CORR)
    if resume is not None:
        plan.append(("resumed label line edited (line 4)", ["byte-identical to the resume source"],
                     lambda d: d["label_lines"].__setitem__(3, _line_edit(d["label_lines"], 3)), False))
    if parked is not None:
        k = len(resume) if resume is not None and len(resume) < parked["n_lines"] else parked["n_lines"] - 1
        plan.append((f"parked label line edited (line {k + 1})", ["byte-identical to the parked copy", "parked prefix"],
                     lambda d, k=k: d["label_lines"].__setitem__(k, _line_edit(d["label_lines"], k)), False))
    tests = []
    for name, targets, fn, boot in plan:
        bad = copy.deepcopy(data)
        fn(bad)
        try:
            cc, _ = run_checks(bad, a.layout, released, probe_w, a.boot, resume, parked, do_boot=boot)
            failed = [c["name"] for c in cc if not c["ok"]]
        except Exception as e:  # noqa: BLE001  recorded, but only a targeted check failing counts
            failed = [f"raised {type(e).__name__}: {e}"[:200]]
        hit = any(t in f for f in failed for t in targets)
        tests.append({"name": name, "rejected": hit, "targeted_checks": targets, "failed_checks": failed[:8]})

    rec = {"validator": "validate/validate_cohort_v2.py", "run": a.run, "layout": a.layout,
           "label": "separately implemented local validation", "inputs": inputs,
           "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in tests),
           "checks": checks, "corruption_tests": tests, "recomputed": recomputed,
           "tolerances": {"point_metrics": V.EXACT, "probe_scores": V.PROBE_TOL, "bootstrap_bounds": V.BOOT_TOL,
                          "reported_stream_spread": 0.01},
           "unused_resampling_streams": [UNUSED_STREAM + s for s in (0, 1, 2)]}
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1, default=float)
    print(json.dumps({"passed": rec["passed"], "checks": len(checks), "failed": [c["name"] for c in checks if not c["ok"]],
                      "corruptions": len(tests), "not_rejected": [t["name"] for t in tests if not t["rejected"]],
                      "primary_endpoint": recomputed.get("primary_endpoint"),
                      "outcome": recomputed.get("analysis-cohort.json", {}).get("outcome_rule")}, indent=1))
    return 0 if rec["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
