"""Synthetic 500-trace run in the AMENDMENT-5 layout, for testing validate_cohort_v2.py and compare_rerun.py.

No real label, feature or score is used: questions and reference answers come from the released traces,
everything else is drawn from numpy default_rng(seed). Traces 7 and 401 get no labeled chunk, so the
"drop out by construction" path is exercised. The analyses are written afterwards by the sealed
scripts/analyze.py, run as a separate process, so the validator is checked against the producer's
arithmetic. Writes only under private/scratch-v2-fixture/.

  python validate/fixture_v2.py --out private/scratch-v2-fixture/first --seed 1
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_run as V  # noqa: E402

EMPTY = (7, 401)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--flip-labels", type=int, default=0, help="flip this many labels after id 338 (rerun fixture)")
    a = ap.parse_args()
    out = os.path.join(V.PKG, a.out)
    if not out.startswith(os.path.join(V.PKG, "private", "scratch-v2-fixture")):
        raise SystemExit("refusing: fixtures live under private/scratch-v2-fixture/")
    os.makedirs(os.path.join(out, "features"), exist_ok=False)
    rng = np.random.default_rng(a.seed)
    released = {int(r["id"]): r for r in V.read_jsonl(os.path.join(V.PKG, V.TRACES))}
    w = V.load_safetensors(V.PROBE)
    direction = rng.normal(size=1536)
    flips = 0
    with open(os.path.join(out, "labels.jsonl"), "w") as fl, open(os.path.join(out, "scores.jsonl"), "w") as fs:
        for i in range(500):
            n_raw = int(rng.integers(3, 14))
            p_right = float(rng.uniform(0.1, 0.9))
            verdicts, symbolic, sources = [], [], []
            for _ in range(n_raw):
                if i in EMPTY or rng.random() < 0.4:
                    verdicts.append({"result": None, "correctness": None, "parse_error": False})
                    symbolic.append(None)
                    sources.append("no_result")
                    continue
                right = bool(rng.random() < p_right)
                judge = right if rng.random() < 0.8 else not right
                sym = right if rng.random() < 0.7 else None
                verdicts.append({"result": "x = 1", "correctness": judge, "parse_error": False})
                symbolic.append(sym)
                sources.append("math_verify" if sym is not None else "judge")
            labels = [s if s is not None else v["correctness"] for v, s in zip(verdicts, symbolic) if v["result"] is not None]
            if a.flip_labels and i > 338 and labels and flips < a.flip_labels:
                k = next(k for k, v in enumerate(verdicts) if v["result"] is not None)
                if symbolic[k] is not None:
                    symbolic[k] = not symbolic[k]
                else:
                    verdicts[k]["correctness"] = not verdicts[k]["correctness"]
                labels[0] = not labels[0]
                flips += 1
            rec = {"id": i, "question": released[i]["instruction"], "answer": released[i]["answer"], "closed_think": True,
                   "n_raw_chunks": n_raw, "verdicts": verdicts, "symbolic": symbolic, "label_sources": sources,
                   "raw_replies": ["synthetic"] * (1 + n_raw // 25), "failed_windows": 0, "judge_seconds": 1.0,
                   "merged_chunks": [f"chunk {k}" for k in range(len(labels))], "labels": labels}
            fl.write(json.dumps(rec) + "\n")
            if not labels:
                continue
            x = rng.normal(scale=0.5, size=(len(labels), 1536)) + np.outer(np.where(labels, 0.02, -0.02), direction)
            x = x.astype(np.float16)
            q = rng.normal(scale=0.5, size=1536).astype(np.float16)
            np.savez_compressed(os.path.join(out, "features", f"{i}.npz"), chunks=x, question=q)
            probe = V.probe_apply(w, x.astype(np.float64))
            lengths = np.cumsum(rng.integers(50, 400, size=len(labels))).tolist()
            fs.write(json.dumps({"id": i, "labels": labels, "token_lengths": [int(t) for t in lengths], "separate_passes": 0,
                                 "probe": probe.tolist(), "probe_question_only": float(V.probe_apply(w, q.astype(np.float64)[None])[0]),
                                 "seconds": 0.1}) + "\n")
    with open(os.path.join(out, "labels.jsonl"), "rb") as f:
        lines = [ln for ln in f.read().split(b"\n") if ln.strip()]
    parked = b"\n".join(lines[:339]) + b"\n"
    with open(os.path.join(os.path.dirname(out), os.path.basename(out) + ".parked-labels.jsonl"), "wb") as f:
        f.write(parked)
    os.makedirs(os.path.join(out + "-resume-source"), exist_ok=False)
    resume = b"\n".join(lines[:330]) + b"\n"
    with open(os.path.join(out + "-resume-source", "labels.jsonl"), "wb") as f:
        f.write(resume)
    rs = hashlib.sha256(resume).hexdigest()
    ps = hashlib.sha256(parked).hexdigest()
    with open(os.path.join(out, "resumed-from.json"), "w") as f:
        json.dump({"sha256_source": rs, "sha256_copy": rs, "traces": 330, "identical": True}, f)
    with open(os.path.join(out, "resumed-in-place.json"), "w") as f:
        json.dump({"parked_lines": 339, "parked_bytes": len(parked), "parked_sha256": ps, "copy_sha256": ps}, f)
    print(json.dumps({"out": a.out, "parked_sha256": ps, "parked_bytes": len(parked), "flipped": flips}))


if __name__ == "__main__":
    main()
