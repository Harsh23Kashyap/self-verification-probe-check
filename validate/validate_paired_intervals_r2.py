"""Second implementation for results/paired-intervals-r2.json (claims C37, C38 and C39, fix round 2).

python3 validate/validate_paired_intervals_r2.py [--n-boot 10000] [--out results/paired-intervals-r2-validation.json]

Inputs: the raw scores.jsonl of cohort-run-4 (last real token) and pad-arm-1 (padded layout), the cohort rule of
PROTOCOL.md (500 rows minus the 12 development ids and the 2 smoke-test ids), the paper's Table 4 row read from
private/paper/paper.txt, and the sealed AMENDMENT-6/7 output results/pad-arm-1-a7/amendment-7-full.json for the two
intervals the producer says it reproduces. Imports nothing from src/, scripts/ or other validators: ROC-AUC is a
weighted Mann-Whitney count over the sorted scores, within-trace AUC from per-trace win counts. Own resampling
stream numpy default_rng(3739), so bounds are compared with the stored ones within Monte Carlo tolerance only.
"""
import argparse
import copy
import hashlib
import json
import os
import re

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = {22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367}
SMOKE = {10, 21}
COHORT = sorted(set(range(500)) - DEV - SMOKE)
TARGET = "results/paired-intervals-r2.json"
CUR = "results/cohort-run-4/scores.jsonl"
PAD = "results/pad-arm-1/scores.jsonl"
A7 = "results/pad-arm-1-a7/amendment-7-full.json"
PAPER = "private/paper/paper.txt"
STREAM = 3739
EXACT = 1e-9
BOUND_TOL = 0.01
DIFFS = {
    "question_only_minus_probe_pooled": ("question_only", "probe", "pooled_auc"),
    "padded_minus_last_real_within_traces": ("padded", "probe", "within_auc_traces"),
    "padded_minus_last_real_within_pairs": ("padded", "probe", "within_auc_pairs"),
    "padded_minus_last_real_pooled": ("padded", "probe", "pooled_auc"),
}


def P(rel):
    return os.path.join(PKG, rel)


def sha(rel):
    with open(P(rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_rows(rel):
    with open(P(rel)) as f:
        return {int(r["id"]): r for r in (json.loads(line) for line in f if line.strip())}


class Scored:
    """Chunk scores of one layout or control, with per-trace owners, for weighted resampling."""

    def __init__(self, ids, score_of, label_of):
        self.ids = ids
        s, y, own = [], [], []
        for k, i in enumerate(ids):
            sc, lab = score_of(i), label_of(i)
            if len(sc) != len(lab):
                raise ValueError(f"trace {i}: {len(sc)} scores, {len(lab)} labels")
            s += list(sc)
            y += list(lab)
            own += [k] * len(lab)
        self.s, self.y, self.own = np.array(s, float), np.array(y, bool), np.array(own)
        order = np.argsort(self.s, kind="stable")
        ss = self.s[order]
        start = np.searchsorted(ss, ss, side="left")
        end = np.searchsorted(ss, ss, side="right")
        self.order, self.start, self.end = order, start, end
        self.pos_sorted = self.y[order]
        # per-trace within counts: wins + half ties of positives over negatives inside the trace
        T = len(ids)
        self.win = np.zeros(T)
        self.pairs = np.zeros(T)
        for k in range(T):
            m = self.own == k
            a, b = self.s[m & self.y], self.s[m & ~self.y]
            if len(a) and len(b):
                d = a[:, None] - b[None, :]
                self.win[k] = (d > 0).sum() + 0.5 * (d == 0).sum()
                self.pairs[k] = len(a) * len(b)

    def stats(self, C):
        """C: (B, T) trace multiplicities. Pooled AUC with chunk weights, both within-trace weightings."""
        # numpy 2.2 matmul on the macOS Accelerate BLAS raises spurious divide and overflow flags on finite
        # inputs; flags are silenced and the outputs are checked for finiteness instead.
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            out = self._stats(C)
        for k, v in out.items():
            if not np.all(np.isfinite(v)):
                raise FloatingPointError(f"non-finite {k}")
        return out

    def _stats(self, C):
        W = C[:, self.own][:, self.order]  # chunk weights in sorted order
        neg = np.where(self.pos_sorted, 0.0, W)
        cum = np.concatenate([np.zeros((len(C), 1)), np.cumsum(neg, axis=1)], axis=1)
        below = cum[:, self.start]
        ties = cum[:, self.end] - cum[:, self.start]
        posw = np.where(self.pos_sorted, W, 0.0)
        num = (posw * (below + 0.5 * ties)).sum(axis=1)
        pooled = num / (posw.sum(axis=1) * neg.sum(axis=1))
        mixed = self.pairs > 0
        within_p = (C @ self.win) / (C @ self.pairs)
        within_t = (C[:, mixed] @ (self.win[mixed] / self.pairs[mixed])) / C[:, mixed].sum(axis=1)
        return {"pooled_auc": pooled, "within_auc_pairs": within_p, "within_auc_traces": within_t}


def build(cur, pad):
    ids = sorted(i for i in COHORT if i in cur)
    return ids, {
        "probe": Scored(ids, lambda i: cur[i]["probe"], lambda i: cur[i]["labels"]),
        "question_only": Scored(ids, lambda i: [cur[i]["probe_question_only"]] * len(cur[i]["labels"]), lambda i: cur[i]["labels"]),
        "padded": Scored(ids, lambda i: pad[i]["probe"], lambda i: pad[i]["labels"]),
    }


def paper_table4():
    with open(P(PAPER)) as f:
        text = f.read()
    sec = text[text.index("MATH", text.index("#Train")):]
    m = re.search(r"R1-Distill-Qwen-1\.5B\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", sec)
    return int(m.group(2)), int(m.group(4))


def bootstrap(tables, T, n_boot, seed, batch=1000):
    rng = np.random.default_rng(seed)
    draws = {k: [] for k in DIFFS}
    for b0 in range(0, n_boot, batch):
        nb = min(batch, n_boot - b0)
        picks = rng.integers(0, T, size=(nb, T))
        C = np.zeros((nb, T))
        for r in range(nb):
            C[r] = np.bincount(picks[r], minlength=T)
        st = {k: t.stats(C) for k, t in tables.items()}
        for name, (a, b, stat) in DIFFS.items():
            draws[name].append(st[a][stat] - st[b][stat])
    return {k: {"lo": float(np.percentile(np.concatenate(v), 2.5)), "hi": float(np.percentile(np.concatenate(v), 97.5))}
            for k, v in draws.items()}


def run_checks(cur, pad, stored, a7, paper, n_boot):
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    ids = sorted(i for i in COHORT if i in cur)
    ck("cohort traces scored", len(ids) == 484 and stored["n_traces"] == len(ids), f"{len(ids)} of {len(COHORT)} cohort ids")
    ck("unscored cohort ids", sorted(set(COHORT) - set(cur)) == [106, 437], str(sorted(set(COHORT) - set(cur))))
    ck("layouts cover the same traces", sorted(i for i in COHORT if i in pad) == ids)
    if not checks[-1]["ok"]:
        return checks, {}
    ids, tables = build(cur, pad)
    ck("layouts share labels", all(pad.get(i, {}).get("labels") == cur[i]["labels"] for i in ids))
    ck("question-only score shared by both layouts",
       all(abs(pad.get(i, {}).get("probe_question_only", -1) - cur[i]["probe_question_only"]) < EXACT for i in ids))
    one = np.ones((1, len(ids)))
    pts = {k: {s: float(v[0]) for s, v in t.stats(one).items()} for k, t in tables.items()}
    for k in tables:
        for s in ("pooled_auc", "within_auc_pairs", "within_auc_traces"):
            want = stored["points"][k][s]
            ck(f"point {k} {s}", abs(pts[k][s] - want) < EXACT, f"{pts[k][s]:.12f} vs {want:.12f}")
    t = tables["probe"]
    counts = {"n_chunks": len(t.y), "traces_with_both_classes": int((t.pairs > 0).sum()), "within_pairs": int(t.pairs.sum()),
              "all_pairs": int(t.y.sum() * (~t.y).sum()), "positive_rate": float(t.y.mean()), "chunks_per_trace": len(t.y) / len(ids)}
    for k, v in counts.items():
        ck(f"count {k}", abs(stored["points"]["probe"][k] - v) < EXACT, f"{v} vs {stored['points']['probe'][k]}")
    ck("question-only pooled AUC equals the probe block's copy",
       abs(stored["points"]["probe"]["question_only_pooled_auc"] - pts["question_only"]["pooled_auc"]) < EXACT)
    for name, (a, b, stat) in DIFFS.items():
        if name in stored["point_differences"]:
            v = pts[a][stat] - pts[b][stat]
            ck(f"point difference {name}", abs(stored["point_differences"][name] - v) < EXACT, f"{v:.12f}")
    mine = bootstrap(tables, len(ids), n_boot, STREAM)
    for name, iv in mine.items():
        for side in ("lo", "hi"):
            want = stored["streams"]["0"][name][side]
            ck(f"bound {name} {side} (own stream {STREAM})", abs(iv[side] - want) <= BOUND_TOL, f"{iv[side]:.4f} vs {want:.4f}")
    for name in DIFFS:
        for side in ("lo", "hi"):
            vals = [stored["streams"][s][name][side] for s in ("0", "1", "2")]
            ck(f"stored streams agree {name} {side}", max(vals) - min(vals) <= BOUND_TOL, str([round(x, 4) for x in vals]))
        ck(f"stored resamples {name}", stored["n_boot"] == 10000 and all(stored["streams"][s][name]["n_finite"] == 10000 for s in ("0", "1", "2")))
    ck("C37 reading: question-only minus probe interval holds 0",
       mine["question_only_minus_probe_pooled"]["lo"] < 0 < mine["question_only_minus_probe_pooled"]["hi"])
    ck("C38 reading: trace-weighted layout difference interval holds 0",
       mine["padded_minus_last_real_within_traces"]["lo"] < 0 < mine["padded_minus_last_real_within_traces"]["hi"])
    for name, key in (("padded_minus_last_real_within_pairs", "within_auc_pairs"), ("padded_minus_last_real_pooled", "pooled_auc")):
        for s in ("0", "1", "2"):
            same = all(abs(stored["streams"][s][name][side] - a7["pad_minus_current"][key]["ci"][s][side]) < EXACT for side in ("lo", "hi"))
            ck(f"same resamples as AMENDMENT-7 {key} stream {s}", same)
    every = cur
    n_all = sum(len(r["labels"]) for r in every.values())
    gap = stored["chunk_gap"]
    problems, chunks = paper
    want = {"ours_traces_scored": len(every), "ours_chunks": n_all, "ours_chunks_per_trace": n_all / len(every),
            "cohort_chunks_per_trace": len(t.y) / len(ids), "paper_problems": problems, "paper_chunks": chunks,
            "paper_chunks_per_trace": chunks / problems,
            "ours_over_paper_per_trace": (n_all / len(every)) / (chunks / problems),
            "fewer_per_trace_fraction": 1 - (n_all / len(every)) / (chunks / problems)}
    for k, v in want.items():
        ck(f"chunk gap {k}", abs(gap[k] - v) < EXACT, f"{v} vs {gap[k]}")
    ck("every scored row has a labeled chunk", all(len(r["labels"]) > 0 for r in every.values()))
    return checks, {"points": pts, "own_stream_bounds": mine, "chunk_gap": want}


def corruptions(cur, pad, stored, a7, paper, n_boot):
    caught = []

    def fails(c, p, s, pp=paper):
        checks, _ = run_checks(c, p, s, a7, pp, n_boot)
        caught.append([x["name"] for x in checks if not x["ok"]])
        return bool(caught[-1])

    out = []
    mixed = next(i for i in COHORT if i in cur and any(cur[i]["labels"]) and not all(cur[i]["labels"]))
    c = copy.deepcopy(cur)
    lab = c[mixed]["labels"]
    j, k = lab.index(True), lab.index(False)
    lab[j], lab[k] = lab[k], lab[j]
    out.append({"name": f"swap a right and a wrong label in mixed trace {mixed}", "rejected": fails(c, pad, stored)})
    p = copy.deepcopy(pad)
    p[mixed]["probe"][0] += 0.3
    out.append({"name": "shift one padded probe score by 0.3", "rejected": fails(cur, p, stored)})
    p = copy.deepcopy(pad)
    p.pop(mixed)
    out.append({"name": "drop one trace from the padded layout", "rejected": fails(cur, p, stored)})
    c = copy.deepcopy(cur)
    c[mixed]["probe_question_only"] = 0.0
    out.append({"name": "zero one question-only score", "rejected": fails(c, pad, stored)})
    s = copy.deepcopy(stored)
    s["streams"]["0"]["question_only_minus_probe_pooled"]["lo"] -= 0.02
    out.append({"name": "widen the stored C37 lower bound by 0.02", "rejected": fails(cur, pad, s)})
    s = copy.deepcopy(stored)
    s["point_differences"]["padded_minus_last_real_within_traces"] += 0.001
    out.append({"name": "move the stored C38 point by 0.001", "rejected": fails(cur, pad, s)})
    out.append({"name": "paper chunk count 4,098 instead of 4,089", "rejected": fails(cur, pad, stored, (paper[0], 4098))})
    for t, names in zip(out, caught):
        t["caught_by"] = names
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--corruption-boot", type=int, default=10000)
    ap.add_argument("--out", default=P("results/paired-intervals-r2-validation.json"))
    a = ap.parse_args(argv)
    cur, pad = read_rows(CUR), read_rows(PAD)
    with open(P(TARGET)) as f:
        stored = json.load(f)
    with open(P(A7)) as f:
        a7 = json.load(f)
    paper = paper_table4()
    checks, recomputed = run_checks(cur, pad, stored, a7, paper, a.n_boot)
    tests = corruptions(cur, pad, stored, a7, paper, a.corruption_boot)
    rec = {"validator": "validate/validate_paired_intervals_r2.py",
           "inputs": {r: sha(r) for r in (TARGET, CUR, PAD, A7, PAPER)},
           "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in tests),
           "n_checks": len(checks), "n_failed": sum(not c["ok"] for c in checks),
           "checks": checks, "corruption_tests": tests,
           "recomputed": {"primary_endpoint": None, "C37_point": recomputed["points"]["question_only"]["pooled_auc"] - recomputed["points"]["probe"]["pooled_auc"],
                          "C38_point": recomputed["points"]["padded"]["within_auc_traces"] - recomputed["points"]["probe"]["within_auc_traces"],
                          **recomputed},
           "resampling_stream": STREAM, "n_boot": a.n_boot, "bound_tolerance": BOUND_TOL,
           "note": "primary_endpoint is null: this file has no sealed primary endpoint; its values are fix-round-2 intervals computed after the point values were known."}
    with open(a.out, "x") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({"passed": rec["passed"], "checks": f"{len(checks) - rec['n_failed']} of {len(checks)}",
                      "corruptions_rejected": f"{sum(t['rejected'] for t in tests)} of {len(tests)}"}))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if rec["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
