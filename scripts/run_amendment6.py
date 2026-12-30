"""AMENDMENT-6 runner: pad-position arm on the stored cohort-run-4 labels (no judging).

  python run_amendment6.py --run pad-arm-1 --phase extras   (no model: controls with intervals, mixed-trace pooled AUC, rule relabel)
  python run_amendment6.py --run pad-arm-1 --phase mixed    (features for the 144 mixed cohort traces, then the mixed-set comparison)
  python run_amendment6.py --run pad-arm-1 --phase rest     (every other labeled trace, then the sealed analyze.py and the cohort comparison)

Checks all four seals before each phase. Each phase writes its own receipts and never overwrites one;
mixed creates the run directory and refuses an existing one, except with --resume after an interruption that
left no receipt; rest needs a mixed phase that exited 0.
"""
import argparse
import gzip
import json
import os
import sys
import time

import common
import run_amendment5 as A5
from prt import integrity  # run_amendment4 puts the toolkit on sys.path

AMEND6_SEAL = "results/freeze-amendment-6.json"
STEP_TIMEOUT = 20 * 3600


def seal_problems(pkg):
    problems = A5.seal_problems(pkg)
    if not os.path.exists(os.path.join(pkg, AMEND6_SEAL)):
        problems.append(f"no seal at {AMEND6_SEAL}")
    else:
        problems += [f"{AMEND6_SEAL}: {p}" for p in integrity.check_seal(pkg, AMEND6_SEAL)]
    return problems


def rc_of(path):
    with gzip.open(path) as f:
        return json.load(f)["returncode"]


def preflight(pkg, run_dir, phase, resume=False):
    problems = seal_problems(pkg)
    rec = os.path.join(run_dir, "receipts")
    if phase == "extras":
        if os.path.exists(os.path.join(pkg, "results", "amendment-6-extras.json")):
            problems.append("results/amendment-6-extras.json exists, refusing to overwrite")
    elif phase == "mixed":
        if resume:
            # an interrupted extraction (reboot, kill) left no receipt; score_pad.py skips the traces already written
            if not os.path.isdir(rec):
                problems.append("--resume needs an existing run directory")
            elif os.listdir(rec):
                problems.append(f"receipts already present: {sorted(os.listdir(rec))}")
        elif os.path.exists(run_dir):
            problems.append(f"run directory exists, refusing to overwrite: {run_dir}")
    else:
        m = os.path.join(rec, "extract-mixed.json.gz")
        if not os.path.isfile(m) or rc_of(m) != 0:
            problems.append("mixed phase has not exited 0")
        if os.path.exists(os.path.join(rec, "extract-rest.json.gz")):
            problems.append("rest receipt exists, refusing to overwrite")
        if resume:
            problems.append("--resume applies to the mixed phase only")
    return problems


def run_steps(run_dir, steps, progress):
    for name, cmd in steps:
        t0 = time.time()
        rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", f"{name}.json.gz"), timeout=STEP_TIMEOUT)
        integrity.append_progress(progress, {"step": name, "returncode": rec["returncode"], "seconds": round(time.time() - t0, 1),
                                             "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        if rec["returncode"] != 0:
            print(f"step {name} failed; receipt kept")
            return 1
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--phase", choices=["extras", "mixed", "rest"], required=True)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args(argv)
    pkg = common.PKG
    run_dir = os.path.join(pkg, "results", a.run)
    problems = preflight(pkg, run_dir, a.phase, a.resume)
    if problems:
        print("refusing to run:\n  " + "\n  ".join(problems))
        return 2
    py, here = sys.executable, os.path.dirname(os.path.abspath(__file__))
    ana = os.path.join(here, "amend6_analysis.py")
    scores = os.path.join(run_dir, "scores.jsonl")
    if a.phase == "extras":
        out_dir = os.path.join(pkg, "results", "amendment-6-extras")
        os.makedirs(os.path.join(out_dir, "receipts"))
        steps = [("extras", [py, ana, "--stage", "extras", os.path.join(pkg, "results", "amendment-6-extras.json")])]
        return run_steps(out_dir, steps, os.path.join(out_dir, "progress.jsonl"))
    if a.phase == "mixed":
        os.makedirs(os.path.join(run_dir, "receipts"), exist_ok=a.resume)
        steps = [("extract-mixed", [py, os.path.join(here, "score_pad.py"), "--out", run_dir, "--ids", "mixed"]),
                 ("analyze-mixed", [py, ana, "--stage", "mixed", "--pad", scores, os.path.join(run_dir, "amendment-6-mixed.json")])]
    else:
        steps = [("extract-rest", [py, os.path.join(here, "score_pad.py"), "--out", run_dir, "--ids", "rest"]),
                 ("analyze-all", [py, os.path.join(here, "analyze.py"), scores, os.path.join(run_dir, "analysis-all.json"), "--subset", "all"]),
                 ("analyze-cohort", [py, os.path.join(here, "analyze.py"), scores, os.path.join(run_dir, "analysis-cohort.json"), "--subset", "cohort"]),
                 ("analyze-full", [py, ana, "--stage", "full", "--pad", scores, os.path.join(run_dir, "amendment-6-full.json")])]
    return run_steps(run_dir, steps, os.path.join(run_dir, "progress.jsonl"))


if __name__ == "__main__":
    sys.exit(main())
