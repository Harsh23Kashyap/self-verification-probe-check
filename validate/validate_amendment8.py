"""Second implementation for AMENDMENT-8 (early-exit replay from stored probe scores).

python3 validate/validate_amendment8.py [--run a8-early-exit-1] [--n-boot 10000] [--out results/amendment-8-validation.json]

Inputs: the raw score files (results/cohort-run-4/scores.jsonl, results/pad-arm-1/scores.jsonl), AMENDMENT-8.md
(rules, matched saving, endpoints, bootstrap, reading rules) and PROTOCOL.md (evaluation cohort). Imports nothing
from src/ or scripts/ and nothing from another validator. Written from the amendment text, not from the producer.
Own resampling stream: numpy default_rng(8088), so bounds are compared with the stored stream 0 within 0.01 (the
amendment's own stream-agreement tolerance), while every point, count and curve value is compared to 1e-9.

Rules recomputed here (AMENDMENT-8, Rules): P(t) stops at the first chunk with probe > t, else the last chunk; S(m)
stops at chunk min(m, n) - 1; Q(t) and M(t) are P(t) fed the question-only score or the trace mean of the chunk
probe scores at every chunk, so each trace stops at its first chunk or its last. Blind families are read at the probe
rule's saving along their knob path with linear interpolation between adjacent settings.
"""
import argparse
import copy
import gzip
import hashlib
import json
import os
import sys

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = {22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367}
SMOKE = {10, 21}
COHORT = sorted(set(range(500)) - DEV - SMOKE)  # PROTOCOL.md cohort rule: 500 MATH-500 ids minus dev and smoke
LAYOUTS = {"last_real_token": "results/cohort-run-4/scores.jsonl", "padded": "results/pad-arm-1/scores.jsonl"}
SEAL = "results/freeze-amendment-8.json"
THRESHOLDS = (0.8, 0.85, 0.9)
CURVE_T = [round(0.05 * k, 2) for k in range(1, 20)] + [0.98]
MARGIN = 0.02
EXACT = 1e-9
BOUND_TOL = 0.01
STREAM = 8088
FAMILIES = ("question_only", "static", "trace_mean")


def P(*a):
    return os.path.join(PKG, *a)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


class Traces:
    """Per-trace arrays for the scored cohort traces, in ascending id order."""

    def __init__(self, rows, problems):
        by = {}
        for r in rows:
            i = int(r["id"])
            if i in by:
                problems.append(f"duplicate id {i}")
            by[i] = r
        self.ids = [i for i in COHORT if i in by and len(by[i]["labels"]) > 0]
        self.n_cohort_present = sum(1 for i in COHORT if i in by)
        self.y, self.c, self.p, self.q = [], [], [], []
        for i in self.ids:
            r = by[i]
            y = np.asarray(r["labels"], bool)
            c = np.asarray(r["token_lengths"], float)
            p = np.asarray(r["probe"], float)
            if not (len(y) == len(c) == len(p)):
                problems.append(f"id {i}: label, token and score arrays differ in length")
            if len(c) > 1 and not np.all(np.diff(c) > 0):
                problems.append(f"id {i}: token lengths do not rise")
            if not (np.all(np.isfinite(p)) and np.isfinite(r["probe_question_only"])):
                problems.append(f"id {i}: non-finite score")
            self.y.append(y)
            self.c.append(c)
            self.p.append(p)
            self.q.append(float(r["probe_question_only"]))
        self.T = len(self.ids)
        self.n = np.array([len(y) for y in self.y])
        self.mixed = np.array([bool(y.any() and not y.all()) for y in self.y])
        self.last_cost = np.array([c[-1] for c in self.c])
        self.first_cost = np.array([c[0] for c in self.c])
        self.last_ok = np.array([y[-1] for y in self.y], float)
        self.first_ok = np.array([y[0] for y in self.y], float)
        self.mean = np.array([float(np.mean(p)) for p in self.p])

    def probe_stop(self, t):
        """Stopping chunk of P(t) per trace: first k with probe > t, else n - 1."""
        out = np.empty(self.T, int)
        for j, p in enumerate(self.p):
            hit = np.nonzero(p > t)[0]
            out[j] = hit[0] if len(hit) else len(p) - 1
        return out

    def at(self, stop):
        cost = np.array([self.c[j][k] for j, k in enumerate(stop)])
        ok = np.array([self.y[j][k] for j, k in enumerate(stop)], float)
        return cost, ok

    def static_table(self, mmax):
        """Cost and correctness of S(m) for m = 1..mmax, shape (mmax, T)."""
        cost = np.empty((mmax, self.T))
        ok = np.empty((mmax, self.T))
        for m in range(1, mmax + 1):
            stop = np.minimum(m, self.n) - 1
            cost[m - 1], ok[m - 1] = self.at(stop)
        return cost, ok


def path_switch(score):
    """Order and tie groups for a family whose traces switch from last chunk to first chunk as its threshold falls."""
    order = np.argsort(-score, kind="stable")
    s = score[order]
    # group boundaries: a new group starts where the sorted score changes
    starts = np.r_[0, np.nonzero(np.diff(s) != 0)[0] + 1]
    return order, starts


def interp(sav_path, acc_path, target):
    """Accuracy at saving target along a non-decreasing saving path; rows are resamples. Shapes (B, K), (B, K), (B,)."""
    B, K = sav_path.shape
    k = (sav_path < target[:, None] - 1e-15).sum(1)
    k = np.clip(k, 1, K - 1)
    rows = np.arange(B)
    s0, s1 = sav_path[rows, k - 1], sav_path[rows, k]
    a0, a1 = acc_path[rows, k - 1], acc_path[rows, k]
    span = s1 - s0
    w = np.where(span > 0, (target - s0) / np.where(span > 0, span, 1.0), 1.0)
    w = np.clip(w, 0.0, 1.0)
    return a0 + w * (a1 - a0)


def evaluate(tr, counts, t):
    """Every endpoint quantity of one threshold for trace multiplicities counts (B x T).

    macOS Accelerate matmul raises spurious floating-point warnings on large float64 products, so they are silenced
    here and every output is checked for finiteness instead."""
    with np.errstate(all="ignore"):
        out, stop = _evaluate(tr, counts, t)
    for k, v in out.items():
        if not np.all(np.isfinite(v)):
            raise FloatingPointError(f"non-finite {k}")
    return out, stop


def _evaluate(tr, counts, t):
    counts = np.asarray(counts, float)
    N = counts.sum(1)
    L = counts @ tr.last_cost
    stop = tr.probe_stop(t)
    pc, pok = tr.at(stop)
    probe_sav = 1 - (counts @ pc) / L
    probe_acc = (counts @ pok) / N
    noexit_acc = (counts @ tr.last_ok) / N
    out = {"probe_accuracy": probe_acc, "probe_saving": probe_sav, "no_exit_accuracy": noexit_acc,
           "probe_minus_no_exit": probe_acc - noexit_acc}
    dsav = tr.last_cost - tr.first_cost
    dacc = tr.first_ok - tr.last_ok
    for name, score in (("question_only", np.asarray(tr.q)), ("trace_mean", tr.mean)):
        order, starts = path_switch(score)
        cd = np.cumsum(counts[:, order] * dsav[order], 1)
        ca = np.cumsum(counts[:, order] * dacc[order], 1)
        ends = np.r_[starts[1:], len(order)] - 1  # last index of each tie group
        sav = np.c_[np.zeros(len(N)), cd[:, ends]] / L[:, None]
        acc = (noexit_acc * N)[:, None] + np.c_[np.zeros(len(N)), ca[:, ends]]
        acc = acc / N[:, None]
        a = interp(sav, acc, probe_sav)
        out[f"{name}_accuracy_at_matched_saving"] = a
        out[f"probe_minus_{name}"] = probe_acc - a
    mmax = int(tr.n.max())
    sc, so = tr.static_table(mmax)
    # knob path from m = mmax (no saving) down to m = 1
    sav = 1 - (counts @ sc[::-1].T) / L[:, None]
    acc = (counts @ so[::-1].T) / N[:, None]
    a = interp(sav, acc, probe_sav)
    out["static_accuracy_at_matched_saving"] = a
    out["probe_minus_static"] = probe_acc - a
    return out, stop


def descriptive(tr, stop):
    early = stop < tr.n - 1
    em = early & tr.mixed
    pok = np.array([tr.y[j][k] for j, k in enumerate(stop)])
    return {"traces_stopped_before_last_chunk": int(early.sum()), "of_them_mixed": int(em.sum()),
            "mixed_early_correct_at_stop": int((pok & em).sum()),
            "mixed_early_correct_at_last_chunk": int((tr.last_ok.astype(bool) & em).sum())}


def curves(tr):
    one = np.ones((1, tr.T))
    L = tr.last_cost.sum()
    probe = []
    for t in CURVE_T:
        pc, pok = tr.at(tr.probe_stop(t))
        probe.append({"threshold": t, "accuracy": float(pok.mean()), "saving": float(1 - pc.sum() / L)})
    static = []
    for m in range(1, 21):
        pc, pok = tr.at(np.minimum(m, tr.n) - 1)
        static.append({"m": m, "accuracy": float(pok.mean()), "saving": float(1 - pc.sum() / L)})
    del one
    return {"probe": probe, "static": static}


def reading(lo, hi, family):
    label = family.replace("_", " ")
    if lo > 0:
        side = f"probe rule gives more accurate exits than the {label} rule at the same token saving"
    elif hi < 0:
        side = f"{label} rule gives more accurate exits than the probe rule at the same token saving"
    else:
        side = f"probe rule not shown to differ from the {label} rule at the same token saving"
    return side, bool(lo > -MARGIN and hi < MARGIN and lo <= 0 <= hi)


def boot_counts(T, n_boot, rng):
    draws = rng.integers(0, T, size=(n_boot, T))
    counts = np.zeros((n_boot, T), np.int32)
    np.add.at(counts, (np.repeat(np.arange(n_boot), T), draws.ravel()), 1)
    return counts


class Checker:
    def __init__(self):
        self.checks = []

    def eq(self, name, ours, stored, tol=EXACT):
        try:
            ok = stored is not None and abs(float(ours) - float(stored)) <= tol
        except (TypeError, ValueError):
            ok = ours == stored
        self.checks.append({"name": name, "ok": bool(ok), "ours": ours, "stored": stored})
        return ok

    def true(self, name, cond, detail=""):
        self.checks.append({"name": name, "ok": bool(cond), "detail": detail})
        return cond


def verify_layout(ck, name, tr, stored, n_boot, do_boot, rng):
    pre = f"{name}:"
    ck.eq(f"{pre} n_traces", tr.T, stored.get("n_traces"))
    ck.eq(f"{pre} n_chunks", int(tr.n.sum()), stored.get("n_chunks"))
    ck.eq(f"{pre} mixed_traces", int(tr.mixed.sum()), stored.get("mixed_traces"))
    ck.eq(f"{pre} max_chunks", int(tr.n.max()), stored.get("max_chunks"))
    ck.true(f"{pre} n_boot 10000 and streams 0 to 2", stored.get("n_boot") == 10000 and stored.get("streams") == [0, 1, 2])
    ones = np.ones((1, tr.T))
    counts = boot_counts(tr.T, n_boot, rng) if do_boot else None
    rec = {}
    for t in THRESHOLDS:
        key = str(t)
        st = stored["thresholds"].get(key, {})
        pt, stop = evaluate(tr, ones, t)
        rec[key] = {"point": {k: float(v[0]) for k, v in pt.items()}}
        for k, v in pt.items():
            ck.eq(f"{pre} t={key} point {k}", float(v[0]), st.get("point", {}).get(k))
        d = descriptive(tr, stop)
        rec[key]["descriptive"] = d
        for k, v in d.items():
            ck.eq(f"{pre} t={key} descriptive {k}", v, st.get("descriptive", {}).get(k))
        ints = st.get("intervals", {})
        # stored identities: the three stored streams agree flags and reading sides follow from stream 0
        for k in pt:
            b = [ints.get(str(s), {}).get(k, {}) for s in (0, 1, 2)]
            agree = all(abs(b[s][e] - b[0][e]) <= BOUND_TOL for s in (1, 2) for e in ("lo", "hi")) if all(b) else None
            ck.eq(f"{pre} t={key} stored streams_agree {k}", agree, st.get("streams_agree_within_0.01", {}).get(k))
        for fam in FAMILIES:
            i0 = ints.get("0", {}).get(f"probe_minus_{fam}", {})
            side, eqv = reading(i0.get("lo", np.nan), i0.get("hi", np.nan), fam)
            sr = st.get("reading", {}).get(fam, {})
            ck.eq(f"{pre} t={key} reading side {fam} from stored stream 0", side, sr.get("side"))
            ck.eq(f"{pre} t={key} reading equivalence {fam} from stored stream 0", eqv, sr.get("equivalent_within_margin"))
        if do_boot:
            bt, _ = evaluate(tr, counts, t)
            own = {}
            for k, v in bt.items():
                lo, hi = (float(x) for x in np.percentile(v, [2.5, 97.5]))
                own[k] = {"lo": lo, "hi": hi, "sd": float(np.std(v, ddof=1))}
                s0 = ints.get("0", {}).get(k, {})
                ck.eq(f"{pre} t={key} own-stream lo {k} vs stored stream 0", lo, s0.get("lo"), BOUND_TOL)
                ck.eq(f"{pre} t={key} own-stream hi {k} vs stored stream 0", hi, s0.get("hi"), BOUND_TOL)
            rec[key]["own_stream_intervals"] = own
            for fam in FAMILIES:
                o = own[f"probe_minus_{fam}"]
                side, eqv = reading(o["lo"], o["hi"], fam)
                ck.eq(f"{pre} t={key} reading side {fam} on own stream", side, st.get("reading", {}).get(fam, {}).get("side"))
                rec[key].setdefault("own_reading", {})[fam] = {"side": side, "equivalent_within_margin": eqv}
    cv = curves(tr)
    sc = stored.get("curves", {})
    for fam, items in cv.items():
        ck.true(f"{pre} curve {fam} length", len(items) == len(sc.get(fam, [])), f"{len(items)} vs {len(sc.get(fam, []))}")
        for a, b in zip(items, sc.get(fam, [])):
            knob = "threshold" if fam == "probe" else "m"
            ck.eq(f"{pre} curve {fam} {knob}={a[knob]} knob", a[knob], b.get(knob))
            ck.eq(f"{pre} curve {fam} {knob}={a[knob]} accuracy", a["accuracy"], b.get("accuracy"))
            ck.eq(f"{pre} curve {fam} {knob}={a[knob]} saving", a["saving"], b.get("saving"))
    # endpoints block is the t = 0.85 stream-0 copy
    ep = stored.get("endpoints", {})
    st = stored["thresholds"].get("0.85", {})
    for e, fam in (("E8-1", "question_only"), ("E8-2", "static"), ("E8-3", "trace_mean")):
        ck.eq(f"{pre} {e} point equals t=0.85 point", ep.get(e, {}).get("point"), st.get("point", {}).get(f"probe_minus_{fam}"))
        ck.true(f"{pre} {e} interval equals t=0.85 stream 0",
                ep.get(e, {}).get("interval") == st.get("intervals", {}).get("0", {}).get(f"probe_minus_{fam}"))
        ck.eq(f"{pre} {e} margin", ep.get(e, {}).get("margin", ep.get(e, {}).get("reading", {}).get("margin")), MARGIN)
        iv = ep.get(e, {}).get("interval", {})
        side, eqv = reading(iv.get("lo", np.nan), iv.get("hi", np.nan), fam)
        ck.eq(f"{pre} {e} reading side follows from its interval", side, ep.get(e, {}).get("reading", {}).get("side"))
        ck.eq(f"{pre} {e} equivalence follows from its interval", eqv,
              ep.get(e, {}).get("reading", {}).get("equivalent_within_margin"))
    # definitional identity: the probe rule and every blind rule agree on every non-mixed trace
    stop = tr.probe_stop(0.85)
    _, pok = tr.at(stop)
    nm = ~tr.mixed
    ck.true(f"{pre} identity: non-mixed traces have equal accuracy under every rule",
            np.array_equal(pok[nm], tr.last_ok[nm]) and np.array_equal(tr.first_ok[nm], tr.last_ok[nm]))
    return rec


def run_checks(data, stored, n_boot, do_boot, seed=STREAM):
    ck = Checker()
    recomputed = {}
    rng = np.random.default_rng(seed)
    trs = {}
    for name in LAYOUTS:
        problems = []
        tr = Traces(data[name], problems)
        ck.true(f"{name}: input integrity (lengths, rising tokens, finite scores, unique ids)", not problems, "; ".join(problems[:5]))
        ck.true(f"{name}: cohort ids scored", tr.T == 484, f"{tr.T} of {len(COHORT)} cohort ids with chunks")
        trs[name] = tr
        recomputed[name] = verify_layout(ck, name, tr, stored.get(name, {}), n_boot, do_boot, rng)
    a, b = trs["last_real_token"], trs["padded"]
    ck.true("layouts share ids", a.ids == b.ids)
    ck.true("layouts share labels and token lengths",
            all(np.array_equal(x, y) for x, y in zip(a.y, b.y)) and all(np.array_equal(x, y) for x, y in zip(a.c, b.c)))
    ck.true("padded question-only score equals the last-real-token one", np.array_equal(np.asarray(a.q), np.asarray(b.q)))
    return ck.checks, recomputed


def corrupt(data, stored):
    """Planted corruptions; each is a (name, data, stored) triple that a correct validator must reject."""
    out = []
    lr = data["last_real_token"]
    rows = {int(r["id"]): r for r in lr}
    # pick a mixed cohort trace whose first chunk is under 0.85 and whose label at the 0.85 stop differs from chunk 0
    mixed_ids = [i for i in COHORT if i in rows and len(rows[i]["labels"]) > 2 and any(rows[i]["labels"]) and not all(rows[i]["labels"])]
    i0 = mixed_ids[0]

    d = copy.deepcopy(data)
    r = next(x for x in d["last_real_token"] if int(x["id"]) == i0)
    r["probe"] = r["probe"][::-1]
    out.append((f"reverse the chunk order of probe scores in mixed trace {i0}", d, stored))

    d = copy.deepcopy(data)
    r = next(x for x in d["last_real_token"] if int(x["id"]) == i0)
    r["probe"][0] = 0.99 if r["probe"][0] <= 0.85 else 0.01
    out.append((f"move the chunk-0 probe score of trace {i0} across 0.85", d, stored))

    d = copy.deepcopy(data)
    for lay in LAYOUTS:
        d[lay] = [x for x in d[lay] if int(x["id"]) != i0]
    out.append((f"drop cohort trace {i0} from both layouts", d, stored))

    d = copy.deepcopy(data)
    j0, j1 = mixed_ids[1], mixed_ids[2]
    for x in d["padded"]:
        if int(x["id"]) == j0:
            x["id"] = j1
        elif int(x["id"]) == j1:
            x["id"] = j0
    out.append((f"swap the ids of mixed traces {j0} and {j1} in the padded layout only (membership change)", d, stored))

    d = copy.deepcopy(data)
    flips = 0
    for lay in LAYOUTS:
        for x in d[lay]:
            if int(x["id"]) in mixed_ids[:5]:
                x["labels"][-1] = not x["labels"][-1]
                flips += 1
    out.append(("flip the last-chunk label of the first five mixed traces in both layouts", d, stored))

    d = copy.deepcopy(data)
    r = next(x for x in d["last_real_token"] if int(x["id"]) == i0)
    r["token_lengths"][-1] = int(r["token_lengths"][-1] * 2)
    out.append((f"double the last-chunk token length of trace {i0} (last-real-token layout only)", d, stored))

    d = copy.deepcopy(data)
    perm = np.random.default_rng(1).permutation(len(d["last_real_token"]))
    sc = [d["last_real_token"][k]["probe_question_only"] for k in perm]
    for x, v in zip(d["last_real_token"], sc):
        x["probe_question_only"] = v
    out.append(("shuffle question-only scores across traces (last-real-token layout)", d, stored))

    s = copy.deepcopy(stored)
    s["last_real_token"]["thresholds"]["0.85"]["point"]["probe_minus_question_only"] += 0.01
    s["last_real_token"]["endpoints"]["E8-1"]["point"] += 0.01
    out.append(("raise the stored E8-1 point by 0.01 in amendment-8.json", data, s))

    s = copy.deepcopy(stored)
    s["last_real_token"]["endpoints"]["E8-1"]["reading"]["side"] = "probe rule gives more accurate exits than the question only rule at the same token saving"
    out.append(("rewrite the stored E8-1 reading to a favourable side", data, s))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="a8-early-exit-1")
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--out", default="results/amendment-8-validation.json")
    a = ap.parse_args()
    run = f"results/{a.run}"
    if not os.path.exists(P(run + ".run-record.json")):
        sys.exit(f"refused: {run}.run-record.json does not exist")
    rr = json.load(open(P(run + ".run-record.json")))
    stored_path = f"{run}/amendment-8.json"
    stored = json.load(open(P(stored_path)))
    data = {k: load(P(v)) for k, v in LAYOUTS.items()}

    head = []
    seal = json.load(open(P(SEAL)))
    for f, h in seal["files"].items():
        head.append({"name": f"seal hash {f}", "ok": sha(P(f)) == h})
    head.append({"name": "run record exit 0 and amendment AMENDMENT-8.md", "ok": rr.get("exit_code") == 0 and rr.get("amendment") == "AMENDMENT-8.md"})
    head.append({"name": "stored inputs name the two layout files", "ok": stored.get("inputs") == LAYOUTS})
    rec_files = [f for f in os.listdir(P(run, "receipts")) if f.endswith(".json.gz")]
    for f in rec_files:
        r = json.load(gzip.open(P(run, "receipts", f)))
        for path, h in r.get("input_sha256", {}).items():
            rel = os.path.relpath(path, PKG)
            head.append({"name": f"receipt {f} input hash {rel} equals the file now", "ok": sha(P(rel)) == h})
        head.append({"name": f"receipt {f} returncode 0", "ok": r.get("returncode") == 0})
    head.append({"name": "sealed before run", "ok": seal["sealed_at"] <= rr.get("started", "").replace("+05:30", "+0530")})

    checks, recomputed = run_checks(data, stored, a.n_boot, True)
    checks = head + checks

    ctests = []
    for name, d, s in corrupt(data, stored):
        cc, _ = run_checks(d, s, 0, False)
        failed = [c["name"] for c in cc if not c["ok"]]
        ctests.append({"name": name, "rejected": bool(failed), "caught_by": failed[:12], "n_caught": len(failed)})

    n_fail = sum(not c["ok"] for c in checks)
    e81 = recomputed["last_real_token"]["0.85"]
    rec = {
        "validator": "validate/validate_amendment8.py",
        "amendment": "AMENDMENT-8.md",
        "run": a.run,
        "inputs": {p: sha(P(p)) for p in [stored_path, *LAYOUTS.values()]},
        "passed": n_fail == 0 and all(t["rejected"] for t in ctests),
        "n_checks": len(checks),
        "n_failed": n_fail,
        "checks": checks,
        "corruption_tests": ctests,
        "recomputed": {"primary_endpoint": {"name": "E8-1", "point": e81["point"]["probe_minus_question_only"],
                                            "own_stream_interval": e81["own_stream_intervals"]["probe_minus_question_only"]},
                       "layouts": recomputed},
        "resampling_stream": STREAM,
        "n_boot": a.n_boot,
        "point_tolerance": EXACT,
        "bound_tolerance": BOUND_TOL,
        "note": ("Second implementation from AMENDMENT-8.md and the raw score files; no producer import. Points, counts, "
                 "descriptive counts and curves compared to 1e-9; bounds on an own resampling stream compared with the "
                 "stored stream 0 within 0.01, the amendment's stream-agreement tolerance. Interval method: percentile "
                 "2.5 and 97.5 over 10,000 problem-cluster resamples of the 484 scored cohort traces."),
    }
    with open(P(a.out), "w") as f:
        json.dump(rec, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({"out": a.out, "passed": rec["passed"], "checks": f"{len(checks) - n_fail} of {len(checks)}",
                      "corruptions_rejected": f"{sum(t['rejected'] for t in ctests)} of {len(ctests)}",
                      "E8-1": rec["recomputed"]["primary_endpoint"]}, indent=1))


if __name__ == "__main__":
    main()
