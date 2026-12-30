"""Post hoc diagnostics on stored files (fix round 3, ruling 1). Written and hashed under the AMENDMENT-11 seal before
it ran; nothing here has a reading rule, and every number is descriptive or carries its own interval.

  R1-a  last labeled chunk against the released final-answer correctness (is_correct), sealed-judge cohort traces
  R1-b  pairs per mixed trace, effective number of traces and a linearised half-width, against the pre-seal
        simulation's generator, to explain the within-trace half-width (about 0.085) against the projected 0.04
  R1-c  per probe (released, AMENDMENT-10 seeds 0 to 4): pooled AUC of the chunk scores minus pooled AUC of the same
        probe read at the end of the question, paired problem-cluster interval
  R1-d  the AMENDMENT-8 probe rule with token saving and accuracy taken to the end of generation: a trace with no
        chunk over the threshold runs to its released final answer (cost = prompt plus whole completion)

python ruling1_diagnostics.py --out <json> [--boot 10000]
"""
import argparse
import json
import os

import numpy as np

import amend9_10_stats as st
import common
from src import features, metrics, probe

J1_RUN = os.path.join(common.PKG, "results", "cohort-run-4")
PROBE_DIR = os.path.join(common.PKG, "results", "a10-retrain-1", "probes")
SEEDS = (0, 1, 2, 3, 4)
THRESHOLDS = (0.8, 0.85, 0.9)


def interval(v):
    v = np.asarray(v, float)
    return {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "sd": float(np.std(v))}


def correct_flags(rows):
    out = {}
    for r in rows:
        v = str(r["is_correct"]).strip().lower()
        if v not in ("true", "false"):
            raise ValueError(f"id {r['id']}: is_correct {r['is_correct']!r}")
        out[int(r["id"])] = v == "true"
    return out


def crosstab(scored, final):
    cells = {}
    for r in scored:
        y = np.asarray(r["labels"], bool)
        key = f"last_{'right' if y[-1] else 'wrong'}__final_{'right' if final[int(r['id'])] else 'wrong'}"
        c = cells.setdefault(key, {"traces": 0, "mixed": 0})
        c["traces"] += 1
        c["mixed"] += int(y.any() and not y.all())
    n = len(scored)
    agree = sum(v["traces"] for k, v in cells.items() if k in ("last_right__final_right", "last_wrong__final_wrong"))
    return {"traces": n, "cells": cells, "last_chunk_right": sum(v["traces"] for k, v in cells.items() if k.startswith("last_right")),
            "final_right": sum(v["traces"] for k, v in cells.items() if k.endswith("final_right")),
            "agree": agree, "disagree": n - agree}


def per_trace(scored):
    w, n, a = [], [], []
    for r in scored:
        s, y = np.asarray(r["probe"], float), np.asarray(r["labels"], bool)
        wins, pairs = metrics._pair_counts(s[y], s[~y])
        if pairs:
            w.append(wins)
            n.append(pairs)
            a.append(wins / pairs)
    return np.array(w), np.array(n, float), np.array(a)


def linearised(n, a):
    """95% half-width of the pair-weighted ratio sum(w)/sum(n) over resampled traces, by the delta method, and Kish's
    effective number of traces for pair weights."""
    A = (n * a).sum() / n.sum()
    hw = 1.96 * np.sqrt(((n * (a - A)) ** 2).sum()) / n.sum()
    kish = n.sum() ** 2 / (n ** 2).sum()
    wsd = np.sqrt((n ** 2 * (a - A) ** 2).sum() / (n ** 2).sum())
    return {"mixed_traces": int(len(n)), "pair_weighted_auc": float(A), "linearised_halfwidth": float(hw),
            "kish_effective_traces": float(kish), "design_effect": float(len(n) / kish),
            "pair_weighted_sd_of_trace_auc": float(wsd), "unweighted_sd_of_trace_auc": float(np.std(a, ddof=1)),
            "pairs": {"total": int(n.sum()), "mean": float(n.mean()), "min": int(n.min()), "q25": float(np.percentile(n, 25)),
                      "median": float(np.median(n)), "q75": float(np.percentile(n, 75)), "max": int(n.max()),
                      "share_of_pairs_in_top_10pct_traces": float(np.sort(n)[::-1][: max(1, int(round(0.1 * len(n))))].sum() / n.sum())}}


def simulated(seed=291, reps=20):
    """The pre-seal simulation's generator (scripts/power_sim.py, cell p_mixed 0.3, delta 0.5: about 140 mixed
    traces), without its bootstrap, to read the same quantities off its traces."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(reps):
        n, a = [], []
        for _t in range(488):
            u = rng.random()
            kind = "mixed" if u < 0.3 else ("right" if u < 0.3 + 0.7 * 0.8 else "wrong")
            lab = rng.random(8) < 0.6 if kind == "mixed" else np.full(8, kind == "right")
            base = rng.normal(1.0 if kind == "right" else (-1.0 if kind == "wrong" else 0.0), 1.2)
            sc = base + 0.5 * lab + rng.normal(0, 1, 8)
            wins, pairs = metrics._pair_counts(sc[lab], sc[~lab])
            if pairs:
                n.append(pairs)
                a.append(wins / pairs)
        out.append(linearised(np.array(n, float), np.array(a)))
    keys = ("mixed_traces", "linearised_halfwidth", "kish_effective_traces", "design_effect", "pair_weighted_sd_of_trace_auc")
    summ = {k: float(np.mean([o[k] for o in out])) for k in keys}
    summ["pairs_mean"] = float(np.mean([o["pairs"]["mean"] for o in out]))
    summ["pairs_max"] = float(np.mean([o["pairs"]["max"] for o in out]))
    summ["replicates"] = reps
    return summ


def chunk_vs_question(rows_by_probe, n_boot, seed=0):
    names = list(rows_by_probe)
    ys = [np.asarray(r["labels"], bool) for r in rows_by_probe[names[0]]]
    N = len(ys)
    rng = np.random.default_rng(seed)
    picks = [rng.integers(0, N, size=N) for _ in range(n_boot)]
    out = {}
    for name in names:
        rows = rows_by_probe[name]
        s = [np.asarray(r["probe"], float) for r in rows]
        q = [np.full(len(y), float(r["probe_question_only"])) for r, y in zip(rows, ys)]

        def diff(pick):
            yy = np.concatenate([ys[j] for j in pick])
            c = metrics.auc(np.concatenate([s[j] for j in pick]), yy)
            qq = metrics.auc(np.concatenate([q[j] for j in pick]), yy)
            return c, qq

        c0, q0 = diff(np.arange(N))
        d = np.array([np.subtract(*diff(p)) for p in picks])
        out[name] = {"chunk_pooled_auc": float(c0), "question_only_pooled_auc": float(q0), "chunk_minus_question": float(c0 - q0),
                     "interval": interval(d), "excludes_0": bool(np.percentile(d, 2.5) > 0 or np.percentile(d, 97.5) < 0)}
    return out


def generation_lengths(scored, released):
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(common.MODEL_DIR)
    lab = {int(r["id"]): r for r in common.read_jsonl(os.path.join(J1_RUN, "labels.jsonl"))}
    full, checked = {}, 0
    for r in scored:
        i = int(r["id"])
        q = lab[i]["question"]
        last_prefix = features.prefix_texts(q, lab[i]["merged_chunks"])[-1]
        n_last = len(tok(last_prefix, add_special_tokens=True)["input_ids"])
        if n_last != r["token_lengths"][-1]:
            raise ValueError(f"id {i}: rebuilt last-chunk prefix has {n_last} tokens, stored {r['token_lengths'][-1]}")
        checked += 1
        n_full = len(tok(features.prompt_text(q) + released[i]["completion"], add_special_tokens=True)["input_ids"])
        if n_full < n_last - 2:
            raise ValueError(f"id {i}: whole generation ({n_full}) shorter than last labeled prefix ({n_last})")
        full[i] = max(n_full, n_last)
    return full, checked


def early_exit_to_end(scored, final, gen, n_boot, seed=0):
    N = len(scored)
    ids = [int(r["id"]) for r in scored]
    G = np.array([gen[i] for i in ids], float)
    F = np.array([final[i] for i in ids], float)
    last = np.array([r["token_lengths"][-1] for r in scored], float)
    rng = np.random.default_rng(seed)
    C = np.zeros((n_boot, N))
    for b in range(n_boot):
        C[b] = np.bincount(rng.integers(0, N, size=N), minlength=N)
    out = {"traces": N, "tokens_whole_generation": int(G.sum()), "tokens_last_labeled_chunk": int(last.sum()),
           "share_of_generation_after_last_labeled_chunk": float(1 - last.sum() / G.sum()),
           "no_exit_accuracy_final_answer": float(F.mean()), "thresholds": {}}
    for t in THRESHOLDS:
        y, cost, early = [], [], []
        for r, i in zip(scored, ids):
            p = np.asarray(r["probe"], float)
            over = np.nonzero(p > t)[0]
            if len(over):
                y.append(float(r["labels"][over[0]]))
                cost.append(float(r["token_lengths"][over[0]]))
                early.append(True)
            else:
                y.append(F[ids.index(i)])
                cost.append(G[ids.index(i)])
                early.append(False)
        y, cost = np.array(y), np.array(cost)
        n = C.sum(axis=1)
        acc, sav, noexit = C @ y / n, 1 - (C @ cost) / (C @ G), C @ F / n
        out["thresholds"][str(t)] = {
            "point": {"accuracy": float(y.mean()), "saving": float(1 - cost.sum() / G.sum()), "no_exit_accuracy": float(F.mean()),
                      "accuracy_minus_no_exit": float(y.mean() - F.mean()), "traces_stopped": int(sum(early))},
            "intervals": {"accuracy": interval(acc), "saving": interval(sav), "accuracy_minus_no_exit": interval(acc - noexit)}}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    cohort = set(common.cohort_ids())
    released = {int(r["id"]): r for r in common.load_rows()}
    final = correct_flags(released.values())
    scored = sorted([r for r in common.read_jsonl(os.path.join(J1_RUN, "scores.jsonl")) if int(r["id"]) in cohort and r["labels"]],
                    key=lambda r: int(r["id"]))
    res = {"label": "post hoc diagnostics (fix round 3, ruling 1), code hashed under the AMENDMENT-11 seal",
           "n_boot": a.boot, "released_final_right": {"all": sum(final.values()), "of": len(final),
                                                       "cohort": sum(final[i] for i in cohort), "cohort_of": len(cohort)}}
    res["R1-a"] = crosstab(scored, final)
    _, n, ar = per_trace(scored)
    res["R1-b"] = {"observed": linearised(n, ar), "simulation_generator": simulated()}
    rows = {"released": scored}
    for s in SEEDS:
        w = probe.load_probe(os.path.join(PROBE_DIR, f"seed-{s}.safetensors"))
        rr = []
        for r in scored:
            z = np.load(os.path.join(J1_RUN, "features", f"{r['id']}.npz"))
            rr.append({"id": r["id"], "labels": r["labels"], "probe": probe.probe_probs(w, z["chunks"].astype(np.float32)).tolist(),
                       "probe_question_only": float(probe.probe_probs(w, z["question"].astype(np.float32)[None])[0])})
        rows[f"seed{s}"] = rr
        assert abs(st.Table(rr).point()["pooled_auc"] - metrics.auc(np.concatenate([x["probe"] for x in rr]),
                                                                    np.concatenate([x["labels"] for x in rr]))) < 1e-12
    res["R1-c"] = chunk_vs_question(rows, a.boot)
    gen, checked = generation_lengths(scored, released)
    res["R1-d"] = early_exit_to_end(scored, final, gen, a.boot)
    res["R1-d"]["prefix_token_counts_rebuilt_and_matched"] = checked
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: res[k] for k in ("released_final_right", "R1-a")}, indent=1))


if __name__ == "__main__":
    main()
