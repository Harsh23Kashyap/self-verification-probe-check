"""Compare every field in dist/data.json back to claims.json and results/. Exit 1 on any difference."""
import hashlib
import json
import os
import sys

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DIST = os.path.join(os.path.dirname(__file__), "..", "dist", "data.json")
RUN = os.path.join(PKG, "results", "cohort-run-4")


def main():
    data = json.load(open(DIST))
    problems = []
    body = {k: v for k, v in data.items() if k != "data_sha256"}
    if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != data["data_sha256"]:
        problems.append("data_sha256 does not match the projected body")
    claims = {c["id"]: c for c in json.load(open(os.path.join(PKG, "claims.json")))["claims"]}
    if len(data["claims"]) != len(claims):
        problems.append("claim count differs from claims.json")
    for c in data["claims"]:
        src = claims.get(c["id"])
        if not src:
            problems.append(f"claim {c['id']} not in claims.json")
        elif src["text"] != c["text"] or src["display_values"] != c["display_values"]:
            problems.append(f"claim {c['id']} differs from claims.json")
    scores = {json.loads(line)["id"]: json.loads(line) for line in open(os.path.join(RUN, "scores.jsonl"))}
    labels = {json.loads(line)["id"]: json.loads(line) for line in open(os.path.join(RUN, "labels.jsonl"))}
    for t in data["traces"]:
        s, lab = scores[t["id"]], labels[t["id"]]
        if t["question"] != lab["question"] or t["reference"] != lab["answer"]:
            problems.append(f"trace {t['id']}: question or reference differs")
        if abs(t["question_only"] - s["probe_question_only"]) > 5e-5:
            problems.append(f"trace {t['id']}: question-only score differs")
        if [c["label"] for c in t["chunks"]] != s["labels"]:
            problems.append(f"trace {t['id']}: labels differ")
        for c, p, e in zip(t["chunks"], s["probe"], s["token_lengths"]):
            if abs(c["probe"] - p) > 5e-5 or c["end_token"] != e:
                problems.append(f"trace {t['id']} chunk {c['i']}: score or end token differs")
        idx = [k for k, src in enumerate(lab["label_sources"]) if src != "no_result"]
        for c, k in zip(t["chunks"], idx):
            raw = (lab["verdicts"][k]["result"] or "").replace("\x08", "\\b")
            if c["source"] != lab["label_sources"][k]:
                problems.append(f"trace {t['id']} chunk {c['i']}: label source differs")
            if c["answer"] != raw and "removed]" not in c["answer"]:
                problems.append(f"trace {t['id']} chunk {c['i']}: answer text differs and was not redacted")
    point = json.load(open(os.path.join(RUN, "analysis-cohort.json")))["point"]
    for k, v in data["summary"]["cohort"].items():
        if point[k] != v:
            problems.append(f"summary {k} differs from analysis-cohort.json")
    if len(data["traces"]) != point["n_traces"] or sum(len(t["chunks"]) for t in data["traces"]) != point["n_chunks"]:
        problems.append("trace or chunk count differs from analysis-cohort.json")
    for p in problems[:30]:
        print("FAIL", p)
    print("projection check", "FAIL" if problems else "PASS", f"({len(data['traces'])} traces, {len(data['claims'])} claims)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
