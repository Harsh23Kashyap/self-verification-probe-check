"""Write results/extension-run.json for a finished sealed run. Never overwrites an existing record.

python write_run_record.py --run <name> --exit-code <n> --queued <iso> --finished <iso> --command "<cmd>"
"""
import argparse
import datetime
import json
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build(run, exit_code, queued, finished, command, pkg=PKG, amendment="AMENDMENT-1.md"):
    run_dir = os.path.join(pkg, "results", run)
    rec_dir = os.path.join(run_dir, "receipts")
    started = None
    if os.path.isdir(rec_dir):
        st = os.stat(rec_dir)
        born = getattr(st, "st_birthtime", st.st_mtime)
        started = datetime.datetime.fromtimestamp(born).astimezone().isoformat(timespec="seconds")
    outputs = sorted(f"results/{run}/{f}" for f in os.listdir(run_dir) if os.path.isfile(os.path.join(run_dir, f))) if os.path.isdir(run_dir) else []
    receipts = sorted(f for f in os.listdir(rec_dir) if f.endswith(".json.gz")) if os.path.isdir(rec_dir) else []
    # the runner creates the run directory only after the heavy lock is granted, so no directory means it never started
    rec = {
        "ran": os.path.isdir(run_dir), "run": run, "command": command, "queued": queued, "started": started, "finished": finished,
        "exit_code": exit_code, "outputs": outputs, "receipts": len(receipts), "receipt_files": receipts,
        "amendment": amendment,
    }
    if exit_code != 0:
        rec["failure_kept"] = True
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--exit-code", type=int, required=True)
    ap.add_argument("--queued", required=True)
    ap.add_argument("--finished", required=True)
    ap.add_argument("--command", required=True)
    ap.add_argument("--amendment", default="AMENDMENT-1.md")
    a = ap.parse_args(argv)
    rec = build(a.run, a.exit_code, a.queued, a.finished, a.command, amendment=a.amendment)
    path = os.path.join(PKG, "results", "extension-run.json")
    if os.path.exists(path):
        path = os.path.join(PKG, "results", f"{a.run}.run-record.json")
    with open(path, "x") as f:
        json.dump(rec, f, indent=1)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
