"""AMENDMENT-12: a probe trained on the end-of-question hidden state only, five seeds, against the AMENDMENT-10 chunk
probe of the same seed on pooled AUC.

Training rows: for every MATH-train trace, the stored end-of-question vector (results/a10-retrain-1/features/<id>.npz,
key "question") repeated once per labeled chunk, with that chunk's label, so the question probe sees the same rows,
labels and weights as the chunk probe and differs only in its input. Recipe, split (train_test_split random_state=42
over trace ids, 798 and 200) and seeds 0 to 4 are AMENDMENT-10's, through amend10_train_eval.train_one.
Test: the stored end-of-question vectors of the cohort under the sealed judge (primary) and the second judge.

python amend12_question_probe.py --run <run dir> --out <json> [--boot 10000]
"""
import argparse
import json
import os

import numpy as np

import amend10_train_eval as a10
import common
from src import metrics, probe

TRAIN_RUN = os.path.join(common.PKG, "results", "a10-retrain-1")
JUDGES = {"j1": os.path.join(common.PKG, "results", "cohort-run-4"), "j2": os.path.join(common.PKG, "results", "a9-judge2-1")}
PRIMARY = "j1"
SEEDS = a10.SEEDS
MARGIN = 0.02


def load_q(run, ids, labels_by_id):
    xs, ys = [], []
    for i in ids:
        z = np.load(os.path.join(run, "features", f"{i}.npz"))
        y = np.asarray(labels_by_id[i], np.float32)
        xs.append(np.repeat(z["question"].astype(np.float32)[None], len(y), axis=0))
        ys.append(y)
    return np.concatenate(xs), np.concatenate(ys)


def interval(v):
    v = np.asarray(v, float)
    return {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "sd": float(np.std(v))}


def reading(iv):
    lo, hi = iv["lo"], iv["hi"]
    if lo > 0:
        side = "chunk probe higher"
    elif hi < 0:
        side = "question-only probe higher"
    else:
        side = "no detected difference"
    return {"side": side, "equivalent_within_margin": bool(-MARGIN < lo and hi < MARGIN),
            "chunk_better_by_more_than_margin": bool(lo > MARGIN), "margin": MARGIN}


def eval_traces(run, cohort):
    rows = sorted([r for r in common.read_jsonl(os.path.join(run, "scores.jsonl")) if int(r["id"]) in cohort and r["labels"]],
                  key=lambda r: int(r["id"]))
    feats = {int(r["id"]): np.load(os.path.join(run, "features", f"{r['id']}.npz")) for r in rows}
    return rows, feats


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    from safetensors.numpy import save_file
    from sklearn.model_selection import train_test_split

    train_scores = {int(r["id"]): r for r in common.read_jsonl(os.path.join(TRAIN_RUN, "scores.jsonl"))}
    tids = sorted(train_scores)
    tr_ids, va_ids = train_test_split(tids, test_size=0.2, random_state=42)
    lab = {i: train_scores[i]["labels"] for i in tids}
    xtr, ytr = load_q(TRAIN_RUN, sorted(tr_ids), lab)
    xva, yva = load_q(TRAIN_RUN, sorted(va_ids), lab)
    cohort = set(common.cohort_ids())
    evals = {j: eval_traces(run, cohort) for j, run in JUDGES.items()}
    os.makedirs(os.path.join(a.run, "probes"))
    res = {"amendment": "AMENDMENT-12.md", "train": {"traces": len(tr_ids), "rows": int(len(ytr)), "positive_rate": float(ytr.mean())},
           "val": {"traces": len(va_ids), "rows": int(len(yva)), "positive_rate": float(yva.mean())},
           "recipe": dict(hidden=a10.HIDDEN, lr=a10.LR, wd=a10.WD, alpha=a10.ALPHA, batch=a10.BATCH, epochs=a10.EPOCHS, patience=a10.PATIENCE),
           "primary_judge": PRIMARY, "margin": MARGIN, "n_boot": a.boot, "seeds": {}, "judges": {}}
    qprobes, cprobes = {}, {}
    for seed in SEEDS:
        w, info = a10.train_one(seed, xtr, ytr, xva, yva)
        path = os.path.join(a.run, "probes", f"question-seed-{seed}.safetensors")
        if os.path.exists(path):
            raise FileExistsError(path)
        save_file(w, path)
        qprobes[seed] = w
        cprobes[seed] = probe.load_probe(os.path.join(TRAIN_RUN, "probes", f"seed-{seed}.safetensors"))
        res["seeds"][str(seed)] = {"training": info}
        print(json.dumps({"seed": seed, **info}), flush=True)
    for j, (rows, feats) in evals.items():
        ys = [np.asarray(r["labels"], bool) for r in rows]
        N = len(rows)
        chunk = {s: [probe.probe_probs(cprobes[s], feats[int(r["id"])]["chunks"].astype(np.float32)) for r in rows] for s in SEEDS}
        qonly = {s: [np.full(len(y), float(probe.probe_probs(qprobes[s], feats[int(r["id"])]["question"].astype(np.float32)[None])[0]))
                     for r, y in zip(rows, ys)] for s in SEEDS}

        def aucs(pick):
            yy = np.concatenate([ys[k] for k in pick])
            c = {s: metrics.auc(np.concatenate([chunk[s][k] for k in pick]), yy) for s in SEEDS}
            q = {s: metrics.auc(np.concatenate([qonly[s][k] for k in pick]), yy) for s in SEEDS}
            return c, q

        c0, q0 = aucs(np.arange(N))
        rng = np.random.default_rng(0)
        draws = {s: {"chunk": [], "question": []} for s in SEEDS}
        for _ in range(a.boot):
            c, q = aucs(rng.integers(0, N, size=N))
            for s in SEEDS:
                draws[s]["chunk"].append(c[s])
                draws[s]["question"].append(q[s])
        out = {"traces": N, "chunks": int(sum(len(y) for y in ys)), "per_seed": {}}
        diffs = []
        for s in SEEDS:
            dc, dq = np.asarray(draws[s]["chunk"]), np.asarray(draws[s]["question"])
            d = dc - dq
            diffs.append(d)
            iv = interval(d)
            out["per_seed"][str(s)] = {"chunk_pooled_auc": float(c0[s]), "question_probe_pooled_auc": float(q0[s]),
                                       "chunk_minus_question": float(c0[s] - q0[s]), "interval": iv,
                                       "chunk_interval": interval(dc), "question_interval": interval(dq), "reading": reading(iv)}
        mean_d = np.mean(diffs, axis=0)
        iv = interval(mean_d)
        out["seed_mean"] = {"chunk_pooled_auc": float(np.mean([c0[s] for s in SEEDS])),
                            "question_probe_pooled_auc": float(np.mean([q0[s] for s in SEEDS])),
                            "chunk_minus_question": float(np.mean([c0[s] - q0[s] for s in SEEDS])), "interval": iv, "reading": reading(iv)}
        sides = {out["per_seed"][str(s)]["reading"]["side"] for s in SEEDS}
        out["same_side_all_seeds"] = len(sides) == 1
        res["judges"][j] = out
    res["primary"] = {"what": "seed mean of chunk probe minus question-only probe pooled AUC, sealed judge",
                      **res["judges"][PRIMARY]["seed_mean"]}
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["primary"], indent=1))


if __name__ == "__main__":
    main()
