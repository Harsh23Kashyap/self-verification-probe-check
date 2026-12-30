"""Check a trace card exported from the bench against the saved data.

python3 tools/check_export.py <card.json> [--data dist/data.json]

Exit 0 when the card's data hash matches the saved data, its claim ids exist, every chunk equals the saved
chunk and both within-trace scores recompute to the stored values. Exit 1 with the reasons otherwise.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def within(scores, labels):
    right = [s for s, y in zip(scores, labels) if y]
    wrong = [s for s, y in zip(scores, labels) if not y]
    if not right or not wrong:
        return None
    return sum(1.0 if r > w else 0.5 if r == w else 0.0 for r in right for w in wrong) / (len(right) * len(wrong))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("card")
    ap.add_argument("--data", default=None)
    a = ap.parse_args()
    path = a.data
    if path is None:
        for cand in ("dist/data.json", "public/data.json", "website/dist/data.json", "website/public/data.json"):
            full = os.path.join(os.path.dirname(HERE), cand) if not cand.startswith("website/") else os.path.join(os.path.dirname(os.path.dirname(HERE)), cand)
            if os.path.exists(full):
                path = full
                break
    data = json.load(open(path))
    card = json.load(open(a.card))
    problems = []
    body = {k: v for k, v in data.items() if k != "data_sha256"}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if digest != data["data_sha256"]:
        problems.append("saved data does not match its own data_sha256")
    if card.get("data_sha256") != data["data_sha256"]:
        problems.append("card data_sha256 differs from the saved data")
    if card.get("package_version") != data["package_version"]:
        problems.append("card package_version differs")
    claim_ids = {c["id"] for c in data["claims"]}
    if not card.get("claim_ids") or not set(card["claim_ids"]) <= claim_ids:
        problems.append("card claim_ids missing or unknown")
    traces = {t["id"]: t for t in data["traces"]}
    t = traces.get(card.get("trace_id"))
    if t is None:
        problems.append(f"trace {card.get('trace_id')} is not in the saved data")
    else:
        if card.get("chunks") != t["chunks"]:
            problems.append("card chunks differ from the saved chunks")
        if card.get("question") != t["question"] or card.get("reference") != t["reference"]:
            problems.append("card question or reference differs")
        if card.get("question_only") != t["question_only"]:
            problems.append("card question-only score differs")
        labels = [c["label"] for c in t["chunks"]]
        wp = within([c["probe"] for c in t["chunks"]], labels)
        wpos = within([c["i"] for c in t["chunks"]], labels)
        for name, got, want, saved in (("within_probe", card.get("within_probe"), wp, t["within_probe"]),
                                       ("within_position", card.get("within_position"), wpos, t["within_position"])):
            if (got is None) != (want is None) or (got is not None and abs(got - want) > 1e-9):
                problems.append(f"{name} {got} does not recompute to {want}")
            if (saved is None) != (want is None) or (saved is not None and abs(saved - round(want, 4)) > 1e-9):
                problems.append(f"saved {name} {saved} does not match the recomputed {want}")
    for p in problems:
        print("FAIL", p)
    print("trace card", "FAIL" if problems else "PASS", f"(trace {card.get('trace_id')}, data {data['data_sha256'][:12]})")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
