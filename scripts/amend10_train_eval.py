"""AMENDMENT-10: retrain the probe with five seeds on MATH-train features, score the evaluation cohort's stored features.

Recipe from the released train_predictor_with_class_weights.py with the released probe's file-name settings
(hidden 16, lr 0.001, weight decay 0.01, alpha 2.0): Adam, BCE with pos_weight = alpha * negatives / positives on the
training part, batch 64, at most 200 epochs, early stop after 10 epochs without a lower validation loss, best state kept.
The 80/20 split uses scikit-learn train_test_split(random_state=42) as released, over traces instead of feature files.
Seeds 0 to 4 set the initial weights and the batch order. CPU, float32.

python amend10_train_eval.py --run <a10 run dir> --out <json>
"""
import argparse
import json
import os

import numpy as np

import amend9_10_stats as st
import common
from src import probe

EVAL_RUN = os.path.join(common.PKG, "results", "cohort-run-4")
SEEDS = (0, 1, 2, 3, 4)
HIDDEN, LR, WD, ALPHA, BATCH, EPOCHS, PATIENCE = 16, 1e-3, 0.01, 2.0, 64, 200, 10


def load_xy(run, ids, labels_by_id):
    xs, ys = [], []
    for i in ids:
        z = np.load(os.path.join(run, "features", f"{i}.npz"))
        xs.append(z["chunks"].astype(np.float32))
        ys.append(np.asarray(labels_by_id[i], np.float32))
    return np.concatenate(xs), np.concatenate(ys)


def train_one(seed, xtr, ytr, xva, yva):
    import torch

    torch.manual_seed(seed)
    np.random.seed(seed)
    model = torch.nn.Sequential()
    model.add_module("hidden", torch.nn.Linear(xtr.shape[1], HIDDEN))
    model.add_module("relu", torch.nn.ReLU())
    model.add_module("output", torch.nn.Linear(HIDDEN, 1))
    pos_weight = torch.tensor([ALPHA * float((ytr == 0).sum()) / float((ytr == 1).sum())])
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    opt = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=WD)
    xt, yt, xv, yv = map(torch.from_numpy, (xtr, ytr, xva, yva))
    gen = torch.Generator().manual_seed(seed)
    best, best_state, stale, history = np.inf, None, 0, []
    for epoch in range(EPOCHS):
        model.train()
        order = torch.randperm(len(xt), generator=gen)
        for b in range(0, len(order), BATCH):
            idx = order[b:b + BATCH]
            opt.zero_grad()
            loss = loss_fn(model(xt[idx]).squeeze(-1), yt[idx])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            vloss = float(loss_fn(model(xv).squeeze(-1), yv))
        history.append(vloss)
        if vloss < best:
            best, stale = vloss, 0
            best_state = {k: v.detach().clone().numpy() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale == PATIENCE:
                break
    weights = {k: v.astype(np.float32) for k, v in best_state.items()}
    return weights, {"epochs_run": len(history), "best_val_loss": best, "pos_weight": float(pos_weight)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    from safetensors.numpy import save_file
    from sklearn.model_selection import train_test_split

    train_scores = {int(r["id"]): r for r in common.read_jsonl(os.path.join(a.run, "scores.jsonl"))}
    tids = sorted(train_scores)
    tr_ids, va_ids = train_test_split(tids, test_size=0.2, random_state=42)
    lab = {i: train_scores[i]["labels"] for i in tids}
    xtr, ytr = load_xy(a.run, sorted(tr_ids), lab)
    xva, yva = load_xy(a.run, sorted(va_ids), lab)

    cohort = set(common.cohort_ids())
    eval_rows = [r for r in common.read_jsonl(os.path.join(EVAL_RUN, "scores.jsonl")) if int(r["id"]) in cohort]
    eval_rows.sort(key=lambda r: int(r["id"]))
    eval_x = {int(r["id"]): np.load(os.path.join(EVAL_RUN, "features", f"{r['id']}.npz")) for r in eval_rows}
    released = st.Table(eval_rows)
    os.makedirs(os.path.join(a.run, "probes"), exist_ok=True)
    res = {"train": {"traces": len(tr_ids), "chunks": int(len(ytr)), "positive_rate": float(ytr.mean())},
           "val": {"traces": len(va_ids), "chunks": int(len(yva)), "positive_rate": float(yva.mean())},
           "eval_traces": len(eval_rows), "recipe": dict(hidden=HIDDEN, lr=LR, wd=WD, alpha=ALPHA, batch=BATCH, epochs=EPOCHS, patience=PATIENCE),
           "released_probe": {"point": released.point()}, "seeds": {}}
    tables = {"released": released}
    for seed in SEEDS:
        w, info = train_one(seed, xtr, ytr, xva, yva)
        path = os.path.join(a.run, "probes", f"seed-{seed}.safetensors")
        if os.path.exists(path):
            raise FileExistsError(path)
        save_file(w, path)
        rows = []
        for r in eval_rows:
            z = eval_x[int(r["id"])]
            rows.append({"id": r["id"], "labels": r["labels"],
                         "probe": probe.probe_probs(w, z["chunks"].astype(np.float32)).tolist(),
                         "probe_question_only": float(probe.probe_probs(w, z["question"].astype(np.float32)[None])[0])})
        t = st.Table(rows)
        tables[f"seed{seed}"] = t
        res["seeds"][str(seed)] = {"training": info, "point": t.point()}
        print(json.dumps({"seed": seed, **info, **{k: res["seeds"][str(seed)]["point"][k] for k in ("pooled_auc", "within_auc_pairs", "within_auc_traces")}}), flush=True)
    res["bootstrap_0"] = st.bootstrap(tables, a.boot, 0, diff_pairs=[(f"seed{s}", "released") for s in SEEDS])
    pts = [res["seeds"][str(s)]["point"] for s in SEEDS]
    res["across_seeds"] = {k: {"mean": float(np.mean([p[k] for p in pts])), "sd": float(np.std([p[k] for p in pts], ddof=1)),
                               "min": float(min(p[k] for p in pts)), "max": float(max(p[k] for p in pts))}
                           for k in ("pooled_auc", "within_auc_pairs", "within_auc_traces", "pooled_minus_within", "question_only_pooled_auc")}
    res["n_boot"] = a.boot
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
