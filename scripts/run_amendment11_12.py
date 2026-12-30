"""Runner for AMENDMENT-11 (both judges, stored probes), AMENDMENT-12 (question-only probe) and the ruling 1
diagnostics. No judge call, no generation, no feature extraction.

  python run_amendment11_12.py --arm a11 --run a11-judges-1
  python run_amendment11_12.py --arm r1  --run r1-diagnostics-1
  python run_amendment11_12.py --arm a12 --run a12-question-probe-1   (through prt heavy, PRT_HEAVY_GB=2)

Checks every seal in results/freeze*.json (the arm's own seal must be one of them), refuses an existing run
directory, runs one step with a gzip receipt and a progress line, then writes results/<run>.run-record.json.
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

ARMS = {
    "a11": {"seal": "results/freeze-amendment-11.json", "script": "amend11_across_judges.py", "out": "amendment-11.json",
            "amendment": "AMENDMENT-11.md", "extra": []},
    "r1": {"seal": "results/freeze-amendment-11.json", "script": "ruling1_diagnostics.py", "out": "ruling1-diagnostics.json",
           "amendment": "AMENDMENT-11.md", "extra": []},
    "a12": {"seal": "results/freeze-amendment-12.json", "script": "amend12_question_probe.py", "out": "amendment-12.json",
            "amendment": "AMENDMENT-12.md", "extra": ["--run", "{run_dir}"]},
}
INPUTS = ("results/cohort-run-4/scores.jsonl", "results/a9-judge2-1/scores.jsonl", "results/a10-retrain-1/scores.jsonl",
          "results/a10-retrain-1/probes/seed-0.safetensors", "results/a10-retrain-1/probes/seed-4.safetensors")
STEP_TIMEOUT = 3 * 3600


def preflight(pkg, arm, run_dir):
    problems = []
    if not os.path.exists(os.path.join(pkg, ARMS[arm]["seal"])):
        problems.append(f"no seal at {ARMS[arm]['seal']}")
    for path in sorted(glob.glob(os.path.join(pkg, "results", "freeze*.json"))):
        rel = os.path.relpath(path, pkg)
        problems += [f"{rel}: {p}" for p in integrity.check_seal(pkg, rel)]
    problems += [f"missing input {r}" for r in INPUTS if not os.path.isfile(os.path.join(pkg, r))]
    if os.path.exists(run_dir):
        problems.append(f"run directory exists, refusing to overwrite: {run_dir}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=sorted(ARMS))
    ap.add_argument("--run", required=True)
    a = ap.parse_args(argv)
    pkg, cfg = common.PKG, ARMS[a.arm]
    run_dir = os.path.join(pkg, "results", a.run)
    problems = preflight(pkg, a.arm, run_dir)
    if problems:
        print("refusing to run:\n  " + "\n  ".join(problems))
        return 2
    queued = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(os.path.join(run_dir, "receipts"))
    py, here = sys.executable, os.path.dirname(os.path.abspath(__file__))
    cmd = [py, os.path.join(here, cfg["script"]), "--out", os.path.join(run_dir, cfg["out"])]
    cmd += [x.format(run_dir=run_dir) for x in cfg["extra"]]
    t0 = time.time()
    rec = integrity.run_with_receipt(cmd, os.path.join(run_dir, "receipts", f"{a.arm}.json.gz"), timeout=STEP_TIMEOUT,
                                     inputs=[os.path.join(pkg, r) for r in INPUTS])
    integrity.append_progress(os.path.join(run_dir, "progress.jsonl"),
                              {"step": a.arm, "returncode": rec["returncode"], "seconds": round(time.time() - t0, 1),
                               "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    rc = 0 if rec["returncode"] == 0 else 1
    print(rec["stdout"][-6000:], end="")
    if rc:
        print(f"step {a.arm} failed; receipt kept\n{rec['stderr'][-4000:]}")
    finished = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    command = f"cd $PKG && environment/.venv/bin/python scripts/run_amendment11_12.py --arm {a.arm} --run {a.run}"
    if a.arm == "a12":
        command = ("cd $PKG/../../toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- $PKG/environment/.venv/bin/python "
                   f"$PKG/scripts/run_amendment11_12.py --arm a12 --run {a.run}")
    subprocess.run([py, os.path.join(here, "write_run_record.py"), "--run", a.run, "--exit-code", str(rc), "--queued", queued,
                    "--finished", finished, "--command", command, "--amendment", cfg["amendment"]], check=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
