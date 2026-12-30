"""Re-read every display value in claims.json from the file and JSON pointer it cites.

Each claim carries "checks": [{"display": "0.838", "source": "results/x.json#/point/pooled_auc", "op": "round:3"}].
Ops: round:N (float rounded to N places), int (integer, commas allowed in display), len (list length),
pct:N (fraction shown as a percentage to N places), text (display string appears verbatim in the file).
Every display value must be covered by at least one check, and CLAIMS.md must contain every claim text.
"""
import json
import os
import sys


def resolve(pkg, source):
    path, _, pointer = source.partition("#")
    full = os.path.join(pkg, path)
    if not pointer:
        return open(full, encoding="utf-8").read()
    node = json.load(open(full))
    for part in pointer.lstrip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def expected(value, op):
    if op == "int":
        return f"{int(value):,}"
    if op == "len":
        return f"{len(value):,}"
    if op.startswith("round:"):
        return f"{float(value):.{int(op.split(':')[1])}f}"
    if op.startswith("pct:"):
        return f"{100 * float(value):.{int(op.split(':')[1])}f}"
    raise ValueError(f"unknown op {op}")


def main(pkg):
    claims = json.load(open(os.path.join(pkg, "claims.json")))["claims"]
    claims_md = open(os.path.join(pkg, "CLAIMS.md"), encoding="utf-8").read()
    problems, n_checks = [], 0
    for c in claims:
        cid = c["id"]
        if c["text"] not in claims_md:
            problems.append(f"{cid}: text not found verbatim in CLAIMS.md")
        covered = set()
        for chk in c.get("checks", []):
            n_checks += 1
            try:
                value = resolve(pkg, chk["source"])
            except (KeyError, IndexError, ValueError, OSError) as exc:
                problems.append(f"{cid}: cannot resolve {chk['source']}: {exc!r}")
                continue
            if chk["op"] == "text":
                ok = chk["display"] in (value if isinstance(value, str) else json.dumps(value))
                got = "(text search)"
            else:
                got = expected(value, chk["op"])
                ok = got == chk["display"] or got.replace(",", "") == chk["display"].replace(",", "")
            if not ok:
                problems.append(f"{cid}: display {chk['display']} but {chk['source']} gives {got}")
            if chk["display"] not in c["text"]:
                problems.append(f"{cid}: checked value {chk['display']} does not appear in the claim text")
            covered.add(chk["display"])
        for dv in c.get("display_values", []):
            if dv not in covered:
                problems.append(f"{cid}: display value {dv} has no check")
    for p in problems:
        print("FAIL", p)
    print(f"{len(claims)} claims, {n_checks} checks, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
