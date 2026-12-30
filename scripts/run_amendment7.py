"""AMENDMENT-7 runner: the corrected `full` analysis of the AMENDMENT-6 pad arm, on the stored pad-arm-1 scores.

  python run_amendment7.py --run pad-arm-1-a7

Checks all five seals, needs pad-arm-1 to have extract-rest exit 0 and the failed analyze-full receipt kept,
refuses an existing run directory, runs one step with a receipt and a progress line, then writes the run record
(results/<run>.run-record.json, because results/extension-run.json exists).
"""
import argparse
import gzip
import json
import os
import subprocess
import sys
import time

import common
import run_amendment6 as A6R
from prt import integrity

AMEND7_SEAL = "results/freeze-amendment-7.json"
SOURCE_RUN = "pad-arm-1"
STEP_TIMEOUT = 3 * 3600


def seal_problems(pkg):
    problems = A6R.seal_problems(pkg)
    if not os.path.exists(os.path.join(pkg, AMEND7_SEAL)):
        problems.append(f"no seal at {AMEND7_SEAL}")
    else:
        problems += [f"{AMEND7_SEAL}: {p}" for p in integrity.check_seal(pkg, AMEND7_SEAL)]
    return problems


def receipt_rc(path):
    with gzip.open(path) as f:
        return json.load(f)["returncode"]


def preflight(pkg, run_dir):
    problems = seal_problems(pkg)
    rec = os.path.join(pkg, "results", SOURCE_RUN, "receipts")
    want = {"extract-mixed": 0, "extract-rest": 0, "analyze-full": 1}
    for name, rc in want.items():
        p = os.path.join(rec, f"{name}.json.gz")
        if not os.path.isfile(p):
            problems.append(f"{SOURCE_RUN} has no {name} receipt")
        elif receipt_rc(p) != rc:
            problems.append(f"{SOURCE_RUN} {name} receipt has returncode {receipt_rc(p)}, expected {rc}")
    if os.path.exists(os.path.join(pkg, "results", SOURCE_RUN, "amendment-6-full.json")):
        problems.append(f"{SOURCE_RUN}/amendment-6-full.json exists; this amendment is for the failed step only")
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
    queued = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(os.path.join(run_dir, "receipts"))
    py, here = sys.executable, os.path.dirname(os.path.abspath(__file__))
    scores = os.path.join(pkg, "results", SOURCE_RUN, "scores.jsonl")
    inputs = [scores, os.path.join(pkg, "results", "cohort-run-4", "scores.jsonl"),
              os.path.join(pkg, "results", "cohort-run-4", "labels.jsonl")]
    cmd = [py, os.path.join(here, "amend7_analysis.py"), "--pad", scores, os.path.join(run_dir, "amendment-7-full.json")]
    t0 = time.time()
    rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", "analyze-full.json.gz"),
                                     timeout=STEP_TIMEOUT, inputs=inputs)
    integrity.append_progress(os.path.join(run_dir, "progress.jsonl"),
                              {"step": "analyze-full", "returncode": rec["returncode"], "seconds": round(time.time() - t0, 1),
                               "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    rc = 0 if rec["returncode"] == 0 else 1
    print(rec["stdout"], end="")
    if rc:
        print(f"step analyze-full failed; receipt kept\n{rec['stderr']}")
    finished = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    command = f"cd $PKG && environment/.venv/bin/python scripts/run_amendment7.py --run {a.run}"
    subprocess.run([py, os.path.join(here, "write_run_record.py"), "--run", a.run, "--exit-code", str(rc), "--queued", queued,
                    "--finished", finished, "--command", command, "--amendment", "AMENDMENT-7.md"], check=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
