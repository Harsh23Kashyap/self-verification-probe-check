"""AMENDMENT-5 runner: the AMENDMENT-4 runner with the judge on the dedicated server (scripts/label_amend5.py).

  python run_amendment5.py --run cohort-run-4 --phase label --resume-in-place   (finish the parked run, ids 339 to 499)
  python run_amendment5.py --run cohort-run-4 --phase score                     (AMENDMENT-4 score phase, unchanged)
  python run_amendment5.py --run cohort-rerun-1 --phase label                   (clean rerun: new directory, every trace)
  python run_amendment5.py --run cohort-rerun-1 --phase score

--resume-in-place accepts only cohort-run-4 in the parked state recorded in AMENDMENT-5.md (labels.jsonl with that
sha256 and byte length, no label receipt, no progress file, no scores). Before the first judge call it writes a byte
copy of the parked labels and results/cohort-run-4/resumed-in-place.json, once; after the label step it checks that
the parked bytes are still the file's prefix. Every phase checks all three seals first; nothing is overwritten.
"""
import argparse
import json
import os
import sys
import time

import common
import label_amend5
import run_amendment4 as A4
from prt import integrity  # run_amendment4 puts the toolkit on sys.path

AMEND5_SEAL = "results/freeze-amendment-5.json"
LABEL_STEP_TIMEOUT = A4.LABEL_STEP_TIMEOUT
PARKED = {"run": "cohort-run-4", "lines": 339, "first_id": 0, "last_id": 338, "bytes": 6234254,
          "sha256": "2c5280fdfcf25db671692a0d483c5ff0d075fe333a8949df12934a27fbbb3206"}


def seal_problems(pkg):
    problems = A4.seal_problems(pkg)
    if not os.path.exists(os.path.join(pkg, AMEND5_SEAL)):
        problems.append(f"no seal at {AMEND5_SEAL}")
    else:
        problems += [f"{AMEND5_SEAL}: {p}" for p in integrity.check_seal(pkg, AMEND5_SEAL)]
    return problems


def parked_copy_path(pkg, parked):
    return os.path.join(pkg, "results", f"{parked['run']}.parked-labels.jsonl")


def prefix_sha256(path, n_bytes):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read(n_bytes))
    return h.hexdigest()


def label_preflight(pkg, run_dir, resume_in_place, parked=PARKED):
    problems = seal_problems(pkg)
    if not resume_in_place:
        if os.path.exists(run_dir):
            problems.append(f"run directory exists, refusing to overwrite: {run_dir}")
        return problems
    if os.path.basename(run_dir) != parked["run"]:
        return problems + [f"--resume-in-place applies only to {parked['run']}"]
    labels = os.path.join(run_dir, "labels.jsonl")
    if not os.path.isfile(labels):
        return problems + [f"no labels.jsonl in {run_dir}"]
    size = os.path.getsize(labels)
    if size != parked["bytes"] or integrity.sha256_file(labels) != parked["sha256"]:
        problems.append(f"labels.jsonl is not in the parked state ({size} bytes; expected {parked['bytes']} bytes, sha256 {parked['sha256'][:12]})")
    else:
        ids = [r["id"] for r in common.read_jsonl(labels)]
        if ids != list(range(parked["first_id"], parked["last_id"] + 1)):
            problems.append("parked labels.jsonl ids are not 0..n-1 in order")
    if not os.path.isfile(os.path.join(run_dir, "resumed-from.json")):
        problems.append("no resumed-from.json (AMENDMENT-4 copy record)")
    rec_dir = os.path.join(run_dir, "receipts")
    if os.path.isdir(rec_dir) and os.listdir(rec_dir):
        problems.append(f"receipts already present: {sorted(os.listdir(rec_dir))}")
    for name in ("progress.jsonl", "scores.jsonl", "resumed-in-place.json", "judge-retries.jsonl"):
        if os.path.exists(os.path.join(run_dir, name)):
            problems.append(f"{name} exists; the run is not in the parked state")
    if os.path.exists(parked_copy_path(pkg, parked)):
        problems.append(f"{os.path.relpath(parked_copy_path(pkg, parked), pkg)} exists, refusing to overwrite")
    return problems


def record_parked(pkg, run_dir, parked=PARKED, server=None):
    """Byte copy of the parked labels plus a write-once record of the parked state; returns the record."""
    src = os.path.join(run_dir, "labels.jsonl")
    dst = parked_copy_path(pkg, parked)
    with open(src, "rb") as a, integrity.open_new(dst, "xb") as b:
        b.write(a.read())
    rec = {
        "run": parked["run"], "labels": f"results/{parked['run']}/labels.jsonl", "parked_lines": parked["lines"],
        "parked_ids": [parked["first_id"], parked["last_id"]], "parked_bytes": parked["bytes"],
        "parked_sha256": parked["sha256"], "copy": os.path.relpath(dst, pkg), "copy_sha256": integrity.sha256_file(dst),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "judge_url": label_amend5.JUDGE_URL,
        "judge_server": server or {}, "amendment": "AMENDMENT-5.md",
    }
    rec["identical"] = rec["copy_sha256"] == parked["sha256"]
    with integrity.open_new(os.path.join(run_dir, "resumed-in-place.json")) as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--phase", choices=["label", "score"], required=True)
    ap.add_argument("--resume-in-place", action="store_true")
    a = ap.parse_args(argv)
    pkg = common.PKG
    run_dir = os.path.join(pkg, "results", a.run)
    if a.phase == "score":
        problems = seal_problems(pkg)
        if problems:
            print("refusing to run:\n  " + "\n  ".join(problems))
            return 2
        return A4.main(["--run", a.run, "--phase", "score"])
    problems = label_preflight(pkg, run_dir, a.resume_in_place) + label_amend5.server_problems()
    if problems:
        print("refusing to run:\n  " + "\n  ".join(problems))
        return 2
    if a.resume_in_place:
        os.makedirs(os.path.join(run_dir, "receipts"), exist_ok=True)
        rec = record_parked(pkg, run_dir, server={"version": label_amend5.SERVER_VERSION, "model": label_amend5.labeling.JUDGE_MODEL,
                                                  "digest": label_amend5.MODEL_DIGEST})
        print(json.dumps(rec), flush=True)
        if not rec["identical"]:
            print("parked copy check failed")
            return 3
    else:
        os.makedirs(os.path.join(run_dir, "receipts"))
    here = os.path.dirname(os.path.abspath(__file__))
    steps = [("label", [sys.executable, os.path.join(here, "label_amend5.py"), "--split", "all", "--out", run_dir], LABEL_STEP_TIMEOUT)]
    rc = A4.run_steps(run_dir, steps)
    if a.resume_in_place:
        intact = prefix_sha256(os.path.join(run_dir, "labels.jsonl"), PARKED["bytes"]) == PARKED["sha256"]
        print(json.dumps({"parked_prefix_intact": intact}), flush=True)
        if not intact:
            return 3
    if rc == 0:
        print(json.dumps({"run": a.run, "phase": a.phase, "outputs": sorted(os.listdir(run_dir))}))
    return rc


if __name__ == "__main__":
    sys.exit(main())
