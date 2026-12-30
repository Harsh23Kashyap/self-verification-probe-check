"""Name the current execute record without editing the first one.

results/extension-run.json keeps the cohort-run-2 failure (AMENDMENT-2) and is never edited. When a later run
finishes with exit 0, this writes results/extension-run-disposition.json once, naming that run's record.

python point_execute_record.py --record results/cohort-run-4.run-record.json [--amendment AMENDMENT-5.md]
"""
import argparse
import json
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = "results/extension-run-disposition.json"


def build(pkg, record, amendment):
    with open(os.path.join(pkg, record)) as f:
        rec = json.load(f)
    if rec.get("ran") is not True or rec.get("exit_code") != 0:
        raise ValueError(f"{record} is not a finished run with exit 0")
    missing = [o for o in rec.get("outputs", []) if not os.path.exists(os.path.join(pkg, o))]
    if missing or not rec.get("outputs"):
        raise ValueError(f"{record} lists missing or no outputs: {missing[:5]}")
    return {"superseded": [{
        "record": "extension-run.json", "superseded_by": os.path.basename(record), "amendment": amendment,
        "reason": "extension-run.json records the cohort-run-2 failure and stays unedited; the named record is the "
                  "first run of the sealed extension that finished with exit 0",
    }], "current_record": record, "run": rec.get("run"), "exit_code": rec.get("exit_code"),
        "receipts": rec.get("receipts"), "outputs": rec.get("outputs")}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", required=True)
    ap.add_argument("--amendment", default="AMENDMENT-5.md")
    a = ap.parse_args(argv)
    out = build(PKG, a.record, a.amendment)
    with open(os.path.join(PKG, OUT), "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
