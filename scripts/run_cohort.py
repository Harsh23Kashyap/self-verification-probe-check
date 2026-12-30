"""Sealed runner for the full MATH-500 run (baseline fidelity on all 500 problems, extension on the cohort).

Refuses to start if any sealed file changed or if the run directory already exists.
python run_cohort.py --run <name>
"""
import argparse
import json
import os
import subprocess
import sys
import time

import common

sys.path.insert(0, os.path.join(common.ROOT, "toolkit"))
from prt import integrity  # noqa: E402


def preflight(pkg, run_dir):
    if not os.path.exists(os.path.join(pkg, "results", "freeze.json")):
        return ["no seal at results/freeze.json"]
    problems = integrity.check_seal(pkg)
    if os.path.exists(run_dir):
        problems.append(f"run directory exists, refusing to overwrite: {run_dir}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args(argv)
    pkg = common.PKG
    run_dir = os.path.join(pkg, "results", a.run)
    problems = preflight(pkg, run_dir)
    if problems:
        print("refusing to run:\n  " + "\n  ".join(problems))
        return 2
    os.makedirs(os.path.join(run_dir, "receipts"))
    py = sys.executable
    here = os.path.dirname(os.path.abspath(__file__))
    steps = [
        ("label", [py, os.path.join(here, "label_traces.py"), "--split", "all", "--out", run_dir]),
        ("score", [py, os.path.join(here, "score_traces.py"), "--out", run_dir]),
        ("analyze-all", [py, os.path.join(here, "analyze.py"), os.path.join(run_dir, "scores.jsonl"), os.path.join(run_dir, "analysis-all.json"), "--subset", "all"]),
        ("analyze-cohort", [py, os.path.join(here, "analyze.py"), os.path.join(run_dir, "scores.jsonl"), os.path.join(run_dir, "analysis-cohort.json"), "--subset", "cohort"]),
    ]
    progress = os.path.join(run_dir, "progress.jsonl")
    for name, cmd in steps:
        t0 = time.time()
        rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", f"{name}.json.gz"), timeout=8 * 3600)
        integrity.append_progress(progress, {"step": name, "returncode": rec["returncode"], "seconds": round(time.time() - t0, 1)})
        if rec["returncode"] != 0:
            print(f"step {name} failed; receipt kept")
            return 1
    print(json.dumps({"run": a.run, "outputs": sorted(os.listdir(run_dir))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
