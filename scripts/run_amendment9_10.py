"""Sealed runner for AMENDMENT-9 (second judge family) and AMENDMENT-10 (five-seed probe retraining).

python run_amendment9_10.py --arm a9|a10 --run <name> --phase label|score|analyze

Checks every seal in results/freeze*.json first. The label phase creates the run directory, or resumes it when the
label phase has not yet exited 0 (label_traces.py and score_traces.py skip finished traces, so a resume never redoes
or overwrites one). A later phase runs only after the phase before it exited 0, and no phase runs twice after exit 0.
One gzip receipt per attempt (<phase>.attempt-<n>.json.gz), progress in <run>/progress.jsonl.
"""
import argparse
import glob
import json
import os
import sys
import time

import common

sys.path.insert(0, os.path.join(common.ROOT, "toolkit"))
from prt import integrity  # noqa: E402

PHASES = ("label", "score", "analyze")
TIMEOUTS = {"label": 30 * 3600, "score": 16 * 3600, "analyze": 6 * 3600}


def seal_problems(pkg):
    problems = []
    for path in sorted(glob.glob(os.path.join(pkg, "results", "freeze*.json"))):
        problems += integrity.check_seal(pkg, os.path.relpath(path, pkg))
    if not os.path.exists(os.path.join(pkg, "results", "freeze-amendment-9-10.json")):
        problems.append("no seal at results/freeze-amendment-9-10.json")
    return problems


def finished(run_dir):
    done = set()
    for r in common.read_jsonl(os.path.join(run_dir, "progress.jsonl")):
        if r.get("returncode") == 0:
            done.add(r["step"])
    return done


def phase_problems(run_dir, phase):
    if phase == "label":
        if os.path.exists(run_dir) and "label" in finished(run_dir):
            return [f"label phase already exited 0 in {run_dir}"]
        return []
    if not os.path.isdir(run_dir):
        return [f"no run directory {run_dir}"]
    done = finished(run_dir)
    before = PHASES[PHASES.index(phase) - 1]
    problems = [] if before in done else [f"phase {before} has not exited 0"]
    if phase in done:
        problems.append(f"phase {phase} already exited 0")
    return problems


def command(arm, run_dir, phase, py, here):
    if phase == "label":
        return [py, os.path.join(here, "label_amend9_10.py"), "--arm", arm, "--out", run_dir]
    if phase == "score":
        return [py, os.path.join(here, "score_traces.py"), "--out", run_dir]
    script = "amend9_analysis.py" if arm == "a9" else "amend10_train_eval.py"
    out = "amendment-9.json" if arm == "a9" else "amendment-10.json"
    return [py, os.path.join(here, script), "--run", run_dir, "--out", os.path.join(run_dir, out)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["a9", "a10"], required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--phase", choices=PHASES, required=True)
    a = ap.parse_args(argv)
    pkg = common.PKG
    run_dir = os.path.join(pkg, "results", a.run)
    problems = seal_problems(pkg) + phase_problems(run_dir, a.phase)
    if problems:
        print("refusing to run:\n  " + "\n  ".join(problems), flush=True)
        return 2
    os.makedirs(os.path.join(run_dir, "receipts"), exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(run_dir, "receipts", f"{a.phase}.attempt-{n}.json.gz")):
        n += 1
    cmd = command(a.arm, run_dir, a.phase, sys.executable, os.path.dirname(os.path.abspath(__file__)))
    t0 = time.time()
    rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", f"{a.phase}.attempt-{n}.json.gz"), timeout=TIMEOUTS[a.phase])
    integrity.append_progress(os.path.join(run_dir, "progress.jsonl"), {
        "step": a.phase, "attempt": n, "returncode": rec["returncode"], "timed_out": rec["timed_out"],
        "seconds": round(time.time() - t0, 1), "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    sys.stdout.write(rec["stdout"][-3000:])
    sys.stderr.write(rec["stderr"][-3000:])
    return 0 if rec["returncode"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
