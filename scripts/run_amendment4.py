"""AMENDMENT-4 runner. Same steps and step commands as the sealed scripts/run_cohort.py, except that the
label step runs scripts/label_amend4.py (judge timeout 1800 s, at most 2 retries on timeout).

Two phases, so the light label phase and the model phase can each declare their own memory budget:
  python run_amendment4.py --run cohort-run-4 --phase label --resume-from cohort-run-3
  python run_amendment4.py --run cohort-run-4 --phase score
  python run_amendment4.py --run cohort-rerun-1 --phase label        (clean rerun: relabels every trace)

--resume-from copies the source run's labels.jsonl byte for byte into the new run directory and checks the copy;
the sealed label script then skips those traces. Checks both seals before each phase; never overwrites a result.
"""
import argparse
import gzip
import json
import os
import shutil
import sys
import time

import common

sys.path.insert(0, os.path.join(common.ROOT, "toolkit"))
from prt import integrity  # noqa: E402

AMEND_SEAL = "results/freeze-amendment-4.json"
LABEL_STEP_TIMEOUT = 14 * 3600
OTHER_STEP_TIMEOUT = 8 * 3600


def seal_problems(pkg):
    problems = []
    for seal in ("results/freeze.json", AMEND_SEAL):
        if not os.path.exists(os.path.join(pkg, seal)):
            problems.append(f"no seal at {seal}")
        else:
            problems += [f"{seal}: {p}" for p in integrity.check_seal(pkg, seal)]
    return problems


def receipt_rc(path):
    with gzip.open(path) as f:
        return json.load(f)["returncode"]


def preflight(pkg, run_dir, phase, resume_from=None):
    problems = seal_problems(pkg)
    rec = os.path.join(run_dir, "receipts")
    if phase == "label":
        if os.path.exists(run_dir):
            problems.append(f"run directory exists, refusing to overwrite: {run_dir}")
        if resume_from and not os.path.isfile(os.path.join(pkg, "results", resume_from, "labels.jsonl")):
            problems.append(f"no labels.jsonl in results/{resume_from}")
    else:
        label_receipt = os.path.join(rec, "label.json.gz")
        if not os.path.isfile(label_receipt):
            problems.append("no label receipt; run --phase label first")
        elif receipt_rc(label_receipt) != 0:
            problems.append("label step did not exit 0; a new amendment is needed")
        if os.path.exists(os.path.join(rec, "score.json.gz")):
            problems.append("score receipt exists, refusing to overwrite")
    return problems


def copy_labels(pkg, source, run_dir):
    """Byte-identical copy of the source run's labels; returns the record written to resumed-from.json."""
    src = os.path.join(pkg, "results", source, "labels.jsonl")
    dst = os.path.join(run_dir, "labels.jsonl")
    with open(src, "rb") as a, integrity.open_new(dst, "xb") as b:
        shutil.copyfileobj(a, b)
    s_hash, d_hash = integrity.sha256_file(src), integrity.sha256_file(dst)
    ids = [r["id"] for r in common.read_jsonl(dst)]
    rec = {"source": f"results/{source}/labels.jsonl", "sha256_source": s_hash, "sha256_copy": d_hash,
           "identical": s_hash == d_hash, "traces": len(ids), "first_id": min(ids) if ids else None,
           "last_id": max(ids) if ids else None, "ids_unique": len(set(ids)) == len(ids),
           "copied_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "amendment": "AMENDMENT-4.md"}
    with integrity.open_new(os.path.join(run_dir, "resumed-from.json")) as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    return rec


def run_steps(run_dir, steps):
    progress = os.path.join(run_dir, "progress.jsonl")
    for name, cmd, timeout in steps:
        t0 = time.time()
        rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", f"{name}.json.gz"), timeout=timeout)
        integrity.append_progress(progress, {"step": name, "returncode": rec["returncode"], "seconds": round(time.time() - t0, 1)})
        if rec["returncode"] != 0:
            print(f"step {name} failed; receipt kept")
            return 1
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--phase", choices=["label", "score"], required=True)
    ap.add_argument("--resume-from")
    a = ap.parse_args(argv)
    pkg = common.PKG
    run_dir = os.path.join(pkg, "results", a.run)
    problems = preflight(pkg, run_dir, a.phase, a.resume_from)
    if problems:
        print("refusing to run:\n  " + "\n  ".join(problems))
        return 2
    py = sys.executable
    here = os.path.dirname(os.path.abspath(__file__))
    if a.phase == "label":
        os.makedirs(os.path.join(run_dir, "receipts"))
        if a.resume_from:
            rec = copy_labels(pkg, a.resume_from, run_dir)
            print(json.dumps(rec))
            if not (rec["identical"] and rec["ids_unique"]):
                print("label copy check failed")
                return 3
        steps = [("label", [py, os.path.join(here, "label_amend4.py"), "--split", "all", "--out", run_dir], LABEL_STEP_TIMEOUT)]
    else:
        steps = [
            ("score", [py, os.path.join(here, "score_traces.py"), "--out", run_dir], OTHER_STEP_TIMEOUT),
            ("analyze-all", [py, os.path.join(here, "analyze.py"), os.path.join(run_dir, "scores.jsonl"), os.path.join(run_dir, "analysis-all.json"), "--subset", "all"], OTHER_STEP_TIMEOUT),
            ("analyze-cohort", [py, os.path.join(here, "analyze.py"), os.path.join(run_dir, "scores.jsonl"), os.path.join(run_dir, "analysis-cohort.json"), "--subset", "cohort"], OTHER_STEP_TIMEOUT),
        ]
    rc = run_steps(run_dir, steps)
    if rc == 0:
        print(json.dumps({"run": a.run, "phase": a.phase, "outputs": sorted(os.listdir(run_dir))}))
    return rc


if __name__ == "__main__":
    sys.exit(main())
