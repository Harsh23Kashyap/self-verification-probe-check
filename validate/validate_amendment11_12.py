"""Second implementation for AMENDMENT-11 (retrained probes under both judges), the ruling 1 diagnostics and
AMENDMENT-12 (trained question-only probe).

python3 validate/validate_amendment11_12.py --arm a11|r1|a12 [--n-boot 10000] [--out ...]

Inputs: raw labels.jsonl, scores.jsonl, features/*.npz and probes/*.safetensors of cohort-run-4 (sealed judge),
a9-judge2-1 (second judge) and a10-retrain-1, the a12 question probes, the released MATH-500 trace file, and the
amendment texts. Imports nothing from src/ or scripts/; helpers come from validator code (validate_run.py,
validate_amendment9_10.py). The pooled AUC under resampling is computed here by a sorted cumulative-sum method,
not the pairwise matrix the earlier validators use. Own resampling stream: numpy default_rng(1112), so bounds are
compared with the stored stream 0 within 0.01; points to 1e-6 (float32 probe arithmetic) or exactly for counts.

R1 is post hoc and AMENDMENT-11 names its quantities without formulas; the formulas used here (Kish n_eff =
(sum n)^2 / sum n^2 over pairs per mixed trace, delta-method half-width 1.96 sqrt(sum (n_i (a_i - A))^2) / sum n)
are the standard ones. The simulation side of R1-b (the pre-seal generator) is not recomputed. R1-d's whole
generation is rebuilt here as the stored last-chunk token count plus the tokens of the released completion after
the last merged chunk (tokenizers library, tokenizer.json), so it is compared within a tolerance, not exactly.
"""
import argparse
import copy
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_run as V  # noqa: E402  (validator arithmetic only)
import validate_amendment9_10 as W  # noqa: E402  (validator code: Table point, probe32, Rec, split)

PKG = W.PKG
P = W.P
COHORT = W.COHORT
J1, J2, A10 = "results/cohort-run-4", "results/a9-judge2-1", "results/a10-retrain-1"
SEALS = ("results/freeze-amendment-11.json", "results/freeze-amendment-12.json")
STREAM = 1112
AUC_TOL = 1e-6
BOUND_TOL = 0.01
METRICS = W.METRICS
MODEL_TOK = os.path.join(os.path.dirname(os.path.dirname(PKG)), "cache", "models",
                         "DeepSeek-R1-Distill-Qwen-1.5B-ad9f0ae", "tokenizer.json")


# ------------------------------------------------------------ fast resampled statistics (own code)

class Boot:
    """Resampled pooled, within-trace and D for one table of per-trace scores and labels."""

    def __init__(self, table):
        s = np.concatenate(table.s)
        y = np.concatenate(table.y)
        owner = np.concatenate([[k] * len(a) for k, a in enumerate(table.s)]).astype(int)
        order = np.argsort(s, kind="stable")
        s, y, owner = s[order], y[order], owner[order]
        starts = np.r_[0, np.nonzero(np.diff(s) != 0)[0] + 1]
        self.starts, self.y, self.owner = starts, y, owner
        T = len(table.ids)
        self.wc, self.wp, self.at, self.mx = (np.zeros(T) for _ in range(4))
        for k, (a, b) in enumerate(zip(table.s, table.y)):
            if len(b) and b.any() and not b.all():
                self.wc[k], self.wp[k] = V.within_counts(a, b)
                self.at[k], self.mx[k] = self.wc[k] / self.wp[k], 1.0

    def pooled(self, counts):
        w = counts[:, self.owner]
        pos = np.add.reduceat(w * self.y, self.starts, axis=1)
        neg = np.add.reduceat(w * ~self.y, self.starts, axis=1)
        below = np.cumsum(neg, 1) - neg
        with np.errstate(all="ignore"):
            return (pos * (below + 0.5 * neg)).sum(1) / (pos.sum(1) * neg.sum(1))

    def stats(self, counts):
        pooled = self.pooled(counts)
        with np.errstate(all="ignore"):
            within = (counts * self.wc).sum(1) / (counts * self.wp).sum(1)
            traces = (counts * self.at).sum(1) / (counts * self.mx).sum(1)
        return {"pooled_auc": pooled, "within_auc_pairs": within, "within_auc_traces": traces,
                "pooled_minus_within": pooled - within}


def draw(n, n_boot, rng, batch=500):
    for start in range(0, n_boot, batch):
        yield W.draw_counts(n, min(batch, n_boot - start), rng)


def iv(v):
    v = np.concatenate(v)
    v = v[np.isfinite(v)]
    return {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "n_finite": int(len(v))}


def seal_check(r):
    for s in SEALS:
        seal = json.load(open(P(s)))
        for f, h in seal["files"].items():
            r.ok(f"seal {s} {f}", V.sha256(P(f)) == h)


def load_common():
    d = {"sc": {"j1": W.rows_by_id(P(J1, "scores.jsonl")), "j2": W.rows_by_id(P(J2, "scores.jsonl"))},
         "probes": {k: V.load_safetensors(P(A10, "probes", f"seed-{k}.safetensors")) for k in range(5)}}
    d["feat"] = {j: {i: dict(np.load(P(run, "features", f"{i}.npz"))) for i in d["sc"][j] if i in set(COHORT)}
                 for j, run in (("j1", J1), ("j2", J2))}
    return d


def chunk_scores(d, j, w):
    return {i: W.probe32(w, f["chunks"]) for i, f in d["feat"][j].items()}


def labels(d, j):
    return {i: d["sc"][j][i]["labels"] for i in d["feat"][j]}


# ---------------------------------------------------------------- AMENDMENT-11

def run_a11(d, rep, n_boot):
    r = W.Rec()
    unit = sorted(set(i for j in ("j1", "j2") for i in d["sc"][j] if i in set(COHORT)))
    r.close("a11 unit size", len(unit), rep["units"], 0)
    tables = {}
    for j in ("j1", "j2"):
        lab = labels(d, j)
        tables[f"released_{j}"] = W.Table(unit, {i: d["sc"][j][i]["probe"] for i in lab}, lab)
        qrel = {i: [d["sc"][j][i]["probe_question_only"]] * len(lab[i]) for i in lab}
        tables[f"released_{j}_q"] = W.Table(unit, qrel, lab)
        for k, w in d["probes"].items():
            tables[f"seed{k}_{j}"] = W.Table(unit, chunk_scores(d, j, w), lab)
            q = {i: np.full(len(lab[i]), W.probe32(w, d["feat"][j][i]["question"][None])[0]) for i in lab}
            tables[f"seed{k}_{j}_q"] = W.Table(unit, q, lab)
    cells = [k for k in tables if not k.endswith("_q")]
    points = {}
    for k in cells:
        points[k] = tables[k].point()
        points[k]["chunks_per_trace"] = points[k]["n_chunks"] / points[k]["n_traces"]
        points[k]["question_only_pooled_auc"] = tables[k + "_q"].point()["pooled_auc"]
        W.compare_points(r, f"a11 point {k}", points[k], rep["point"][k], AUC_TOL)
    if n_boot:
        boots = {k: Boot(tables[k]) for k in cells}
        pairs = [(f"{p}_j2", f"{p}_j1") for p in ["released"] + [f"seed{k}" for k in range(5)]]
        acc = {k: {m: [] for m in METRICS} for k in cells + [f"{a}_minus_{b}" for a, b in pairs]}
        for c in draw(len(unit), n_boot, np.random.default_rng(STREAM)):
            st = {k: boots[k].stats(c) for k in cells}
            for k in cells:
                for m in METRICS:
                    acc[k][m].append(st[k][m])
            for a, b in pairs:
                for m in METRICS:
                    acc[f"{a}_minus_{b}"][m].append(st[a][m] - st[b][m])
        mine = {k: {m: iv(v) for m, v in dd.items()} for k, dd in acc.items()}
        for k in mine:
            W.compare_bounds(r, f"a11 boot {k}", mine[k], rep["bootstrap"]["0"][k], BOUND_TOL)
    else:
        mine = None
    # range and reading from the points and the stored stream 0 (the reading rule names stream 0)
    b0 = rep["bootstrap"]["0"]
    seeds = [f"seed{k}" for k in range(5)]
    rng_mine = {}
    for m in METRICS:
        v = [points[f"{s}_{j}"][m] for s in seeds for j in ("j1", "j2")]
        lo = [b0[f"{s}_{j}"][m]["lo"] for s in seeds for j in ("j1", "j2")]
        hi = [b0[f"{s}_{j}"][m]["hi"] for s in seeds for j in ("j1", "j2")]
        rng_mine[m] = {"retrained_min": min(v), "retrained_max": max(v), "retrained_lowest_lower_bound": min(lo),
                       "retrained_highest_upper_bound": max(hi),
                       "judge1_mean": float(np.mean([points[f"{s}_j1"][m] for s in seeds])),
                       "judge2_mean": float(np.mean([points[f"{s}_j2"][m] for s in seeds])),
                       "released_j1": points["released_j1"][m], "released_j2": points["released_j2"][m]}
        W.compare_points(r, f"a11 range {m}", rng_mine[m], rep["across_judges_range"][m], AUC_TOL)
    verdicts = {}
    for m in ("within_auc_pairs", "within_auc_traces"):
        l1 = [b0[f"{s}_j1"][m]["lo"] for s in seeds]
        l2 = [b0[f"{s}_j2"][m]["lo"] for s in seeds]
        a1, a2 = all(x > 0.5 for x in l1), all(x > 0.5 for x in l2)
        v = ("above 0.5 for every retrained probe under both judges" if a1 and a2 else
             "depends on the judge" if a1 or a2 else "not above 0.5 for every retrained probe under either judge")
        verdicts[m] = v
        r.ok(f"a11 reading {m}", rep["reading"][m]["verdict"] == v, f"report {rep['reading'][m]['verdict']!r} mine {v!r}")
    dlo = [b0[f"{s}_{j}"]["pooled_minus_within"]["lo"] for s in seeds for j in ("j1", "j2")]
    r.ok("a11 reading D all ten lower bounds above 0",
         rep["reading"]["pooled_minus_within"]["all_ten_lower_bounds_above_0"] == all(x > 0 for x in dlo))
    for p in ["released"] + seeds:
        for m in METRICS:
            e = rep["reading"]["judge_effect"][p][m]
            bb = b0[f"{p}_j2_minus_{p}_j1"][m]
            pt = points[f"{p}_j2"][m] - points[f"{p}_j1"][m]
            r.close(f"a11 judge effect {p} {m} point", pt, e["point"], AUC_TOL)
            r.ok(f"a11 judge effect {p} {m} excludes 0", e["excludes_0"] == (bb["lo"] > 0 or bb["hi"] < 0))
    return r, {"point": points, "across_judges_range": rng_mine, "verdicts": verdicts, "bootstrap_stream_1112": mine}


def a11_judge1_identity(r, rep):
    a10 = json.load(open(P(A10, "amendment-10.json")))
    for k in range(5):
        for m in METRICS:
            r.close(f"a11 seed{k}_j1 {m} equals amendment-10.json", rep["point"][f"seed{k}_j1"][m],
                    a10["seeds"][str(k)]["point"][m], 0)


# ---------------------------------------------------------------- AMENDMENT-12

def load_a12(d):
    d["qprobes"] = {k: V.load_safetensors(P("results/a12-question-probe-1/probes", f"question-seed-{k}.safetensors"))
                    for k in range(5)}
    d["sc_train"] = W.rows_by_id(P(A10, "scores.jsonl"))
    return d


def a12_tables(d, j):
    lab = {i: v for i, v in labels(d, j).items() if len(v)}
    ids = sorted(lab)
    out = {}
    for k in range(5):
        out[f"c{k}"] = W.Table(ids, {i: W.probe32(d["probes"][k], d["feat"][j][i]["chunks"]) for i in ids}, lab)
        out[f"q{k}"] = W.Table(ids, {i: np.full(len(lab[i]), W.probe32(d["qprobes"][k], d["feat"][j][i]["question"][None])[0])
                                     for i in ids}, lab)
    return ids, out


def side(lo, hi):
    return "chunk probe higher" if lo > 0 else ("question-only probe higher" if hi < 0 else "no detected difference")


def run_a12(d, rep, n_boot):
    r = W.Rec()
    r.ok("a12 five question probes 0 to 4", sorted(d["qprobes"]) == [0, 1, 2, 3, 4])
    tr, va = W.sk_split(sorted(d["sc_train"]))
    for part, ids in (("train", tr), ("val", va)):
        y = np.concatenate([np.asarray(d["sc_train"][i]["labels"], float) for i in ids])
        r.close(f"a12 split {part} traces", len(ids), rep[part]["traces"], 0)
        r.close(f"a12 split {part} rows (one per labeled chunk)", len(y), rep[part]["rows"], 0)
        r.close(f"a12 split {part} positive rate", float(y.mean()), rep[part]["positive_rate"], 1e-7)
        if part == "train":
            pw = 2.0 * (1 - y.mean()) / y.mean()
            for k in range(5):
                r.close(f"a12 seed {k} pos_weight = alpha * neg / pos", pw, rep["seeds"][str(k)]["training"]["pos_weight"], 1e-6)
    for k in range(5):
        shapes_c = {n: v.shape for n, v in d["probes"][k].items()}
        shapes_q = {n: v.shape for n, v in d["qprobes"][k].items()}
        r.ok(f"a12 seed {k} question probe has the chunk probe's shapes (same recipe)", shapes_c == shapes_q, shapes_q)
    rec = {}
    for j in ("j1", "j2"):
        ids, t = a12_tables(d, j)
        rj = rep["judges"][j]
        r.close(f"a12 {j} traces", len(ids), rj["traces"], 0)
        r.close(f"a12 {j} chunks", sum(len(x) for x in t["c0"].y), rj["chunks"], 0)
        pts = {}
        for k in range(5):
            c, q = t[f"c{k}"].point()["pooled_auc"], t[f"q{k}"].point()["pooled_auc"]
            pts[k] = {"chunk_pooled_auc": c, "question_probe_pooled_auc": q, "chunk_minus_question": c - q}
            W.compare_points(r, f"a12 {j} seed {k}", pts[k], rj["per_seed"][str(k)], AUC_TOL)
        mean = {m: float(np.mean([pts[k][m] for k in range(5)])) for m in pts[0]}
        W.compare_points(r, f"a12 {j} seed mean", mean, rj["seed_mean"], AUC_TOL)
        mine = None
        if n_boot:
            bs = {n: Boot(x) for n, x in t.items()}
            diffs = {k: [] for k in range(5)}
            dm = []
            for cnt in draw(len(ids), n_boot, np.random.default_rng(STREAM)):
                ds = [bs[f"c{k}"].pooled(cnt) - bs[f"q{k}"].pooled(cnt) for k in range(5)]
                for k in range(5):
                    diffs[k].append(ds[k])
                dm.append(np.mean(ds, 0))
            mine = {"per_seed": {k: iv(v) for k, v in diffs.items()}, "seed_mean": iv(dm)}
            for k in range(5):
                W.compare_bounds(r, f"a12 {j} seed {k}", {"pooled_auc": mine["per_seed"][k]},
                                 {"pooled_auc": rj["per_seed"][str(k)]["interval"]}, BOUND_TOL)
            W.compare_bounds(r, f"a12 {j} seed mean", {"pooled_auc": mine["seed_mean"]},
                             {"pooled_auc": rj["seed_mean"]["interval"]}, BOUND_TOL)
        sides = []
        for key, blk in [(str(k), rj["per_seed"][str(k)]) for k in range(5)] + [("mean", rj["seed_mean"])]:
            lo, hi = blk["interval"]["lo"], blk["interval"]["hi"]
            want = {"side": side(lo, hi), "equivalent_within_margin": lo >= -0.02 and hi <= 0.02,
                    "chunk_better_by_more_than_margin": lo > 0.02}
            got = {k2: blk["reading"][k2] for k2 in want}
            r.ok(f"a12 {j} reading {key} follows the sealed rules from the stored interval", got == want, f"{got} vs {want}")
            if key != "mean":
                sides.append(want["side"])
        r.ok(f"a12 {j} same side all seeds", rj["same_side_all_seeds"] == (len(set(sides)) == 1))
        rec[j] = {"points": pts, "seed_mean": mean, "bootstrap_stream_1112": mine}
    return r, rec


# ---------------------------------------------------------------- ruling 1

def final_flags():
    out = {}
    for row in V.read_jsonl(P(V.TRACES)):
        v = str(row["is_correct"]).strip().lower()
        assert v in ("true", "false"), row["id"]
        out[int(row["id"])] = (v == "true", row["completion"])
    return out


def run_r1(d, rep, n_boot, gen=None):
    r = W.Rec()
    fin = d["final"]
    r.close("r1 released final right, all", sum(v[0] for v in fin.values()), rep["released_final_right"]["all"], 0)
    r.close("r1 released final right, of", len(fin), rep["released_final_right"]["of"], 0)
    r.close("r1 released final right, cohort", sum(fin[i][0] for i in COHORT), rep["released_final_right"]["cohort"], 0)
    sc = d["sc"]["j1"]
    scored = [i for i in COHORT if i in sc and len(sc[i]["labels"])]
    cells = {}
    for i in scored:
        y = sc[i]["labels"]
        key = f"last_{'right' if y[-1] else 'wrong'}__final_{'right' if fin[i][0] else 'wrong'}"
        c = cells.setdefault(key, {"traces": 0, "mixed": 0})
        c["traces"] += 1
        c["mixed"] += int(any(y) and not all(y))
    ra = rep["R1-a"]
    r.close("r1-a traces", len(scored), ra["traces"], 0)
    for k, v in ra["cells"].items():
        r.ok(f"r1-a cell {k}", cells.get(k) == v, f"mine {cells.get(k)} report {v}")
    last = sum(sc[i]["labels"][-1] for i in scored)
    fr = sum(fin[i][0] for i in scored)
    agree = sum(bool(sc[i]["labels"][-1]) == fin[i][0] for i in scored)
    for k, v in (("last_chunk_right", last), ("final_right", fr), ("agree", agree), ("disagree", len(scored) - agree)):
        r.close(f"r1-a {k}", v, ra[k], 0)
    # R1-b observed
    n, a = [], []
    for i in scored:
        s, y = np.asarray(sc[i]["probe"], float), np.asarray(sc[i]["labels"], bool)
        if y.any() and not y.all():
            c, m = V.within_counts(s, y)
            n.append(m)
            a.append(c / m)
    n, a = np.array(n, float), np.array(a)
    A = (n * a).sum() / n.sum()
    kish = n.sum() ** 2 / (n ** 2).sum()
    top = np.sort(n)[::-1][: max(1, int(round(0.1 * len(n))))].sum() / n.sum()
    mine_b = {"mixed_traces": len(n), "pair_weighted_auc": A,
              "linearised_halfwidth": 1.96 * np.sqrt(((n * (a - A)) ** 2).sum()) / n.sum(),
              "kish_effective_traces": kish, "design_effect": len(n) / kish,
              "pair_weighted_sd_of_trace_auc": np.sqrt((n ** 2 * (a - A) ** 2).sum() / (n ** 2).sum()),
              "unweighted_sd_of_trace_auc": float(np.std(a, ddof=1))}
    ob = rep["R1-b"]["observed"]
    W.compare_points(r, "r1-b observed", {k: float(v) if k != "mixed_traces" else v for k, v in mine_b.items()}, ob, 1e-9)
    pairs = {"total": n.sum(), "mean": n.mean(), "min": n.min(), "q25": np.percentile(n, 25), "median": np.median(n),
             "q75": np.percentile(n, 75), "max": n.max(), "share_of_pairs_in_top_10pct_traces": top}
    W.compare_points(r, "r1-b pairs", {k: float(v) for k, v in pairs.items()}, ob["pairs"], 1e-9)
    # R1-c
    lab = {i: sc[i]["labels"] for i in scored}
    tabs = {"released": (W.Table(scored, {i: sc[i]["probe"] for i in scored}, lab),
                         W.Table(scored, {i: [sc[i]["probe_question_only"]] * len(lab[i]) for i in scored}, lab))}
    for k, w in d["probes"].items():
        tabs[f"seed{k}"] = (W.Table(scored, {i: W.probe32(w, d["feat"]["j1"][i]["chunks"]) for i in scored}, lab),
                            W.Table(scored, {i: np.full(len(lab[i]), W.probe32(w, d["feat"]["j1"][i]["question"][None])[0])
                                             for i in scored}, lab))
    rc = rep["R1-c"]
    mine_c = {}
    for name, (tc, tq) in tabs.items():
        c, q = tc.point()["pooled_auc"], tq.point()["pooled_auc"]
        mine_c[name] = {"chunk_pooled_auc": c, "question_only_pooled_auc": q, "chunk_minus_question": c - q}
        W.compare_points(r, f"r1-c {name}", mine_c[name], rc[name], AUC_TOL)
        e = rc[name]["interval"]
        r.ok(f"r1-c {name} excludes_0 follows its interval", rc[name]["excludes_0"] == (e["lo"] > 0 or e["hi"] < 0))
    if n_boot:
        bs = {k: (Boot(a_), Boot(b_)) for k, (a_, b_) in tabs.items()}
        acc = {k: [] for k in tabs}
        for cnt in draw(len(scored), n_boot, np.random.default_rng(STREAM)):
            for k, (bc, bq) in bs.items():
                acc[k].append(bc.pooled(cnt) - bq.pooled(cnt))
        for k in acc:
            mine_c[k]["interval_stream_1112"] = iv(acc[k])
            W.compare_bounds(r, f"r1-c {k}", {"pooled_auc": mine_c[k]["interval_stream_1112"]},
                             {"pooled_auc": rc[k]["interval"]}, BOUND_TOL)
    # R1-d
    rd = rep["R1-d"]
    mine_d = None
    if gen is not None:
        G = np.array([gen[i] for i in scored], float)
        L = np.array([sc[i]["token_lengths"][-1] for i in scored], float)
        F = np.array([fin[i][0] for i in scored], float)
        r.close("r1-d traces", len(scored), rd["traces"], 0)
        r.close("r1-d tokens_last_labeled_chunk", int(L.sum()), rd["tokens_last_labeled_chunk"], 0)
        # tolerance 0.5%, set after a scratch run of this code showed 0.32%: the suffix is tokenized on its own here,
        # the producer tokenizes prompt plus whole completion, so boundary tokens differ; stated in the record
        r.ok("r1-d tokens_whole_generation within 0.5% (suffix tokenized separately here; tolerance set after a scratch run)",
             abs(G.sum() - rd["tokens_whole_generation"]) <= 5e-3 * rd["tokens_whole_generation"],
             f"mine {int(G.sum())} report {rd['tokens_whole_generation']} relative {abs(G.sum() / rd['tokens_whole_generation'] - 1):.4f}")
        r.close("r1-d share after last labeled chunk (tolerance 0.005, as above)", 1 - L.sum() / G.sum(),
                rd["share_of_generation_after_last_labeled_chunk"], 5e-3)
        r.close("r1-d no-exit accuracy from final answers", F.mean(), rd["no_exit_accuracy_final_answer"], 1e-12)
        mine_d = {"tokens_whole_generation": int(G.sum()), "thresholds": {}}
        rng = np.random.default_rng(STREAM)
        C = np.concatenate(list(draw(len(scored), n_boot or 1, rng)))
        for t in (0.8, 0.85, 0.9):
            y, cost, early = [], [], 0
            for k, i in enumerate(scored):
                hit = np.nonzero(np.asarray(sc[i]["probe"], float) > t)[0]
                if len(hit):
                    y.append(float(sc[i]["labels"][hit[0]]))
                    cost.append(float(sc[i]["token_lengths"][hit[0]]))
                    early += 1
                else:
                    y.append(F[k])
                    cost.append(G[k])
            y, cost = np.array(y), np.array(cost)
            pt = {"accuracy": y.mean(), "saving": 1 - cost.sum() / G.sum(), "accuracy_minus_no_exit": y.mean() - F.mean(),
                  "traces_stopped": early}
            st = rd["thresholds"][str(t)]
            r.close(f"r1-d {t} traces_stopped", early, st["point"]["traces_stopped"], 0)
            r.close(f"r1-d {t} accuracy", pt["accuracy"], st["point"]["accuracy"], 1e-12)
            r.close(f"r1-d {t} accuracy_minus_no_exit", pt["accuracy_minus_no_exit"], st["point"]["accuracy_minus_no_exit"], 1e-12)
            r.close(f"r1-d {t} saving (own whole-generation count)", pt["saving"], st["point"]["saving"], 2e-3)
            nn = C.sum(1)
            ivs = {"accuracy": iv([C @ y / nn]), "saving": iv([1 - (C @ cost) / (C @ G)]),
                   "accuracy_minus_no_exit": iv([C @ y / nn - C @ F / nn])}
            if n_boot:
                for m, v in ivs.items():
                    for e in ("lo", "hi"):
                        r.close(f"r1-d {t} {m} {e} (own stream)", v[e], st["intervals"][m][e], BOUND_TOL)
            mine_d["thresholds"][str(t)] = {"point": {k: float(v) for k, v in pt.items()}, "intervals_stream_1112": ivs}
    return r, {"R1-a": cells, "R1-b": {k: float(v) for k, v in mine_b.items()}, "R1-c": mine_c, "R1-d": mine_d}


def whole_generation(d):
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(MODEL_TOK)
    lab = W.rows_by_id(P(J1, "labels.jsonl"))
    sc = d["sc"]["j1"]
    out, miss, worst = {}, [], 0
    for i in COHORT:
        if i not in sc or not len(sc[i]["labels"]):
            continue
        comp = d["final"][i][1]
        # merged chunks do not keep the completion's whitespace, so the last chunk's final 60 non-space
        # characters are located in the completion's non-space characters and mapped back
        tail = "".join(lab[i]["merged_chunks"][-1].split())[-60:]
        keep = [k for k, ch in enumerate(comp) if not ch.isspace()]
        flat = "".join(comp[k] for k in keep)
        pos = flat.rfind(tail) if tail else -1
        if pos < 0:
            miss.append(i)
            out[i] = sc[i]["token_lengths"][-1]
            continue
        suffix = comp[keep[pos + len(tail) - 1] + 1:]
        out[i] = sc[i]["token_lengths"][-1] + (len(tok.encode(suffix, add_special_tokens=False).ids) if suffix else 0)
    return out, miss


# ---------------------------------------------------------------- corruptions

def corruptions(arm, d, rep):
    def mutate(fn):
        e = copy.copy(d)
        e["sc"] = copy.deepcopy(d["sc"])
        e["feat"] = {j: dict(v) for j, v in d["feat"].items()}
        rr = copy.deepcopy(rep)
        fn(e, rr)
        if arm == "a11":
            res, _ = run_a11(e, rr, 0)
        elif arm == "a12":
            res, _ = run_a12(e, rr, 0)
        else:
            res, _ = run_r1(e, rr, 0, gen=None)
        return not res.passed

    def mixed(e, j="j1"):
        return next(i for i in COHORT if i in e["feat"][j] and any(e["sc"][j][i]["labels"]) and not all(e["sc"][j][i]["labels"]))

    def reorder(e, rr):  # swap two chunk vectors of a mixed trace (features feed every retrained score)
        i = mixed(e, "j2" if arm == "a11" else "j1")
        j = "j2" if arm == "a11" else "j1"
        y = e["sc"][j][i]["labels"]
        a, b = y.index(True), y.index(False)
        f = dict(e["feat"][j][i])
        x = f["chunks"].copy()
        x[[a, b]] = x[[b, a]]
        f["chunks"] = x
        e["feat"][j][i] = f
        if arm == "r1":
            p = e["sc"][j][i]["probe"]
            p[a], p[b] = p[b], p[a]

    def score(e, rr):
        j = "j1"
        i = mixed(e, j)
        f = dict(e["feat"][j][i])
        f["chunks"] = f["chunks"] + np.float16(0.5)
        e["feat"][j][i] = f
        e["sc"][j][i]["probe"][0] += 0.3

    def member(e, rr):
        i = sorted(e["feat"]["j1"])[7]
        e["feat"]["j1"].pop(i)
        e["sc"]["j1"].pop(i)

    def flip(e, rr):
        i = mixed(e, "j1")
        e["sc"]["j1"][i]["labels"][-1] = not e["sc"]["j1"][i]["labels"][-1]

    tests = {"reorder two chunks inside a mixed trace": reorder, "change chunk scores of one trace": score,
             "drop one evaluation trace (membership change)": member, "flip one sealed-judge chunk label": flip}
    if arm == "a11":
        tests["reported across-judge minimum of pair-weighted within changed"] = (
            lambda e, rr: rr["across_judges_range"]["within_auc_pairs"].__setitem__("retrained_min", rr["across_judges_range"]["within_auc_pairs"]["retrained_min"] - 0.002))
        tests["reported reading verdict changed"] = (
            lambda e, rr: rr["reading"]["within_auc_pairs"].__setitem__("verdict", "depends on the judge"))
        tests["seed-3 probe weights changed (noise on the hidden layer)"] = (
            lambda e, rr: e.__setitem__("probes", {**e["probes"], 3: {**e["probes"][3], "hidden.weight": e["probes"][3]["hidden.weight"]
                                                                   + np.random.default_rng(3).normal(0, 0.05, e["probes"][3]["hidden.weight"].shape)}}))
    elif arm == "a12":
        tests["question probe seed 1 weights changed (noise on the hidden layer)"] = (
            lambda e, rr: e.__setitem__("qprobes", {**e["qprobes"], 1: {**e["qprobes"][1], "hidden.weight": e["qprobes"][1]["hidden.weight"]
                                                                          + np.random.default_rng(5).normal(0, 0.05, e["qprobes"][1]["hidden.weight"].shape)}}))
        tests["reported seed-mean difference changed"] = (
            lambda e, rr: rr["judges"]["j1"]["seed_mean"].__setitem__("chunk_minus_question", rr["judges"]["j1"]["seed_mean"]["chunk_minus_question"] + 0.002))
        tests["reported reading flipped to equivalent"] = (
            lambda e, rr: rr["judges"]["j1"]["seed_mean"]["reading"].__setitem__("equivalent_within_margin", True))
        tests["training membership changed (split shifts)"] = (
            lambda e, rr: e.__setitem__("sc_train", {k: v for k, v in e["sc_train"].items() if k != min(e["sc_train"])}))
    else:
        tests["one released final answer flipped"] = (
            lambda e, rr: e.__setitem__("final", {**e["final"], COHORT[0]: (not e["final"][COHORT[0]][0], e["final"][COHORT[0]][1])}))
        tests["reported Kish effective traces changed"] = (
            lambda e, rr: rr["R1-b"]["observed"].__setitem__("kish_effective_traces", rr["R1-b"]["observed"]["kish_effective_traces"] + 0.5))
        tests["seed-2 probe weights changed (noise on the hidden layer)"] = (
            lambda e, rr: e.__setitem__("probes", {**e["probes"], 2: {**e["probes"][2], "hidden.weight": e["probes"][2]["hidden.weight"]
                                                                   + np.random.default_rng(2).normal(0, 0.05, e["probes"][2]["hidden.weight"].shape)}}))
    return [{"name": k, "rejected": mutate(f)} for k, f in tests.items()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["a11", "r1", "a12"], required=True)
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--out")
    a = ap.parse_args()
    run = {"a11": "results/a11-judges-1", "r1": "results/r1-diagnostics-1", "a12": "results/a12-question-probe-1"}[a.arm]
    out_name = {"a11": "amendment-11.json", "r1": "ruling1-diagnostics.json", "a12": "amendment-12.json"}[a.arm]
    if not os.path.exists(P(run + ".run-record.json")):
        sys.exit(f"refused: {run}.run-record.json does not exist")
    rep_path = f"{run}/{out_name}"
    rep = json.load(open(P(rep_path)))
    seal_r = W.Rec()
    seal_check(seal_r)
    d = load_common()
    extra = {}
    if a.arm == "a11":
        r, recd = run_a11(d, rep, a.n_boot)
        a11_judge1_identity(r, rep)
    elif a.arm == "a12":
        load_a12(d)
        r, recd = run_a12(d, rep, a.n_boot)
    else:
        d["final"] = final_flags()
        r = W.Rec()
        r.ok("r1 released trace file hash", V.sha256(P(V.TRACES)) == V.TRACES_SHA)
        gen, miss = whole_generation(d)
        extra = {"whole_generation_unlocated_traces": miss}
        r2, recd = run_r1(d, rep, a.n_boot, gen=gen)
        r.checks += r2.checks
        r.ok("r1-d last merged chunk located in every released completion", not miss, f"{len(miss)} not located {miss[:5]}")
    corr = corruptions(a.arm, d, rep)
    checks = seal_r.checks + r.checks
    inputs = [rep_path, f"{J1}/scores.jsonl", f"{J1}/labels.jsonl", f"{J2}/scores.jsonl"] + \
        sorted(os.path.relpath(f, PKG) for f in glob.glob(P(A10, "probes", "*.safetensors")))
    if a.arm == "a12":
        inputs += sorted(os.path.relpath(f, PKG) for f in glob.glob(P(run, "probes", "*.safetensors"))) + [f"{A10}/scores.jsonl"]
    if a.arm == "r1":
        inputs.append(V.TRACES)
    rec = {"validator": f"validate/validate_amendment11_12.py --arm {a.arm}",
           "scope": {"a11": "AMENDMENT-11: retrained and released probes under both judges, points, own-stream bounds, range, reading rules",
                     "a12": "AMENDMENT-12: split, class weight, question probes applied to stored question vectors, points, own-stream bounds, reading rules (training itself is checked by the clean rerun, byte-wise)",
                     "r1": "Ruling 1 diagnostics R1-a, R1-b observed side, R1-c, R1-d (whole generation rebuilt here by suffix tokenization); R1-b simulation side not recomputed"}[a.arm],
           "inputs": {f: V.sha256(P(f)) for f in inputs},
           "resampling_stream": f"numpy default_rng({STREAM}), {a.n_boot} resamples", "bound_tolerance": BOUND_TOL,
           "passed": all(c["ok"] for c in checks) and all(t["rejected"] for t in corr),
           "checks": checks, "corruption_tests": corr, "recomputed": recd, **extra}
    W.write(a.out or {"a11": "results/amendment-11-validation.json", "a12": "results/amendment-12-validation.json",
                      "r1": "results/ruling1-validation.json"}[a.arm], rec)


if __name__ == "__main__":
    main()
