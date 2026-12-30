"""AMENDMENT-8 runner: the early-exit replay on stored probe scores (no model call, no new label).

  python run_amendment8.py --run a8-early-exit-1

Checks every seal in results/freeze*.json (the AMENDMENT-8 seal must be one of them), refuses an existing run
directory, runs one step with a receipt and a progress line, then writes results/<run>.run-record.json.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

import common

sys.path.insert(0, os.path.join(common.ROOT, "toolkit"))
from prt import integrity  # noqa: E402

AMEND8_SEAL = "results/freeze-amendment-8.json"
STEP_TIMEOUT = 3600
INPUTS = ("results/cohort-run-4/scores.jsonl", "results/pad-arm-1/scores.jsonl")


def seal_problems(pkg):
    problems = []
    if not os.path.exists(os.path.join(pkg, AMEND8_SEAL)):
        problems.append(f"no seal at {AMEND8_SEAL}")
    for path in sorted(glob.glob(os.path.join(pkg, "results", "freeze*.json"))):
        rel = os.path.relpath(path, pkg)
        problems += [f"{rel}: {p}" for p in integrity.check_seal(pkg, rel)]
    return problems


def preflight(pkg, run_dir):
    problems = seal_problems(pkg)
    for rel in INPUTS:
        if not os.path.isfile(os.path.join(pkg, rel)):
            problems.append(f"missing input {rel}")
    rec = os.path.join(pkg, "results", "pad-arm-1-a7.run-record.json")
    if not os.path.isfile(rec):
        problems.append("results/pad-arm-1-a7.run-record.json missing (the pad arm is complete only after AMENDMENT-7)")
    else:
        with open(rec) as f:
            if json.load(f).get("exit_code") != 0:
                problems.append("pad-arm-1-a7 run record does not have exit code 0")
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
    inputs = [os.path.join(pkg, rel) for rel in INPUTS]
    cmd = [py, os.path.join(here, "amend8_early_exit.py"), "--scores", inputs[0], "--pad", inputs[1],
           "--out", os.path.join(run_dir, "amendment-8.json")]
    t0 = time.time()
    rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", "early-exit.json.gz"),
                                     timeout=STEP_TIMEOUT, inputs=inputs)
    integrity.append_progress(os.path.join(run_dir, "progress.jsonl"),
                              {"step": "early-exit", "returncode": rec["returncode"], "seconds": round(time.time() - t0, 1),
                               "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    rc = 0 if rec["returncode"] == 0 else 1
    print(rec["stdout"], end="")
    if rc:
        print(f"step early-exit failed; receipt kept\n{rec['stderr']}")
    finished = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    command = f"cd $PKG && environment/.venv/bin/python scripts/run_amendment8.py --run {a.run}"
    subprocess.run([py, os.path.join(here, "write_run_record.py"), "--run", a.run, "--exit-code", str(rc), "--queued", queued,
                    "--finished", finished, "--command", command, "--amendment", "AMENDMENT-8.md"], check=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
