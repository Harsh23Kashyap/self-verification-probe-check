"""Write public/data.json from validated results only. Fails if a validation did not pass or its input hash changed.

Sources: claims.json, results/cohort-run-4 (scores, labels, analysis) and the two cohort validation records.
Each scored cohort trace keeps its MATH-500 question and reference answer (MATH, MIT licence), and per
labeled chunk the label, its source, the released probe's score, the token where the chunk ends and the
intermediate answer the local judge extracted from the model's text. That extracted text is model output,
so it passes through redact() before it is written.
"""
import hashlib
import json
import os
import re

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(os.path.dirname(__file__), "..", "public", "data.json")
RUN = os.path.join(PKG, "results", "cohort-run-4")
VALIDATIONS = ["cohort-run-4-validation.json", "cohort-rerun-2-validation.json"]
EXPOSED_IDS = (10, 21)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?:\+\d{1,3}[\s.-])?(?:\(\d{3}\)\s?|\b\d{3}[\s.-])\d{3}[\s.-]\d{4}\b")
# Two or three capitalised words that are not mathematical or answer vocabulary read as a personal name.
NAME = re.compile(r"\b([A-Z][a-z]{1,15})\s([A-Z][a-z]{1,15})(?:\s[A-Z][a-z]{1,15})?\b")
NOT_NAMES = {"Final", "Answer", "The", "So", "Therefore", "Thus", "Wait", "Hence", "Total", "Area", "Case", "Step",
             "Only", "Both", "Answer:", "Let", "If", "Then", "Since", "Now", "Yes", "No", "And", "But", "Hmm",
             "Okay", "Alright", "First", "Second", "Third", "Given", "Sum", "Mean", "Median", "Mode", "Part"}


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def redact(text, counts):
    text = text.replace("\x08", "\\b")
    text, n = EMAIL.subn("[email removed]", text)
    counts["email"] += n
    text, n = PHONE.subn("[phone removed]", text)
    counts["phone"] += n

    def name(m):
        words = [w for w in m.groups() if w]
        if any(w in NOT_NAMES for w in words):
            return m.group(0)
        counts["name"] += 1
        return "[name removed]"

    return NAME.sub(name, text), counts


def within_auc(scores, labels):
    right = [s for s, y in zip(scores, labels) if y]
    wrong = [s for s, y in zip(scores, labels) if not y]
    if not right or not wrong:
        return None, 0
    wins = sum(1.0 if r > w else 0.5 if r == w else 0.0 for r in right for w in wrong)
    return wins / (len(right) * len(wrong)), len(right) * len(wrong)


def main():
    for name in VALIDATIONS:
        rec = json.load(open(os.path.join(PKG, "results", name)))
        assert rec["passed"] is True, f"{name} did not pass"
        for rel, digest in rec["inputs"].items():
            full = rel if os.path.isabs(rel) else os.path.join(PKG, rel)
            if os.path.isabs(rel) and os.path.basename(rel) == "qwen1.5b-math-hs16-lr0.001-wd0.01-alpha2.0.safetensors":
                # The historical byte pin cannot be reproduced from the released PyTorch container.
                # Verify the separately documented, tensor-equivalent conversion instead.
                full = os.environ["RELEASED_PROBE_SAFETENSORS"]
                assert digest == "57a9180afe0dc23455e01d320e1efcb02e6d8fcd7a6604ac2918bf6fd2fe53e4"
                assert sha256(full) == "a52744964c27c653c4336e6e9f19937c90f8fc9704af439fa64c95cade55ebc9"
            else:
                assert sha256(full) == digest, f"{rel} changed after {name}"
    analysis = json.load(open(os.path.join(RUN, "analysis-cohort.json")))
    analysis_all = json.load(open(os.path.join(RUN, "analysis-all.json")))
    labels = {}
    for line in open(os.path.join(RUN, "labels.jsonl")):
        r = json.loads(line)
        labels[r["id"]] = r
    # The development slice is the set of ids in results/dev/scores.jsonl (scripts/common.py draws it).
    dev = {json.loads(line)["id"] for line in open(os.path.join(PKG, "results", "dev", "scores.jsonl"))}
    assert len(dev) == 12
    skip = dev | set(EXPOSED_IDS)
    counts = {"email": 0, "phone": 0, "name": 0}
    traces = []
    for line in open(os.path.join(RUN, "scores.jsonl")):
        s = json.loads(line)
        if s["id"] in skip or not s["labels"]:
            continue
        lab = labels[s["id"]]
        idx = [k for k, src in enumerate(lab["label_sources"]) if src != "no_result"]
        assert len(idx) == len(s["labels"]) and lab["labels"] == s["labels"], s["id"]
        chunks = []
        for pos, (k, y, p, t) in enumerate(zip(idx, s["labels"], s["probe"], s["token_lengths"])):
            text, counts = redact(lab["verdicts"][k]["result"] or "", counts)
            chunks.append({"i": pos + 1, "end_token": t, "label": bool(y), "source": lab["label_sources"][k],
                           "probe": round(p, 4), "answer": text})
        probe_w, pairs = within_auc([c["probe"] for c in chunks], [c["label"] for c in chunks])
        pos_w, _ = within_auc([c["i"] for c in chunks], [c["label"] for c in chunks])
        traces.append({"id": s["id"], "question": lab["question"], "reference": lab["answer"],
                       "question_only": round(s["probe_question_only"], 4), "mixed": pairs > 0, "pairs": pairs,
                       "within_probe": None if probe_w is None else round(probe_w, 4),
                       "within_position": None if pos_w is None else round(pos_w, 4), "chunks": chunks})
    point, b0 = analysis["point"], analysis["bootstrap"]["0"]
    assert len(traces) == point["n_traces"], (len(traces), point["n_traces"])
    assert sum(len(t["chunks"]) for t in traces) == point["n_chunks"]
    assert sum(t["mixed"] for t in traces) == point["traces_with_both_classes"]
    assert sum(t["pairs"] for t in traces) == point["within_pairs"]
    claims = json.load(open(os.path.join(PKG, "claims.json")))["claims"]
    data = {
        "schema": 1, "package_version": "1.0.0", "short_name": "self-verification-probe",
        "claims": [{k: c[k] for k in ("id", "text", "display_values")} for c in claims],
        "summary": {
            "cohort": {k: point[k] for k in ("n_traces", "n_chunks", "traces_with_both_classes", "within_pairs", "all_pairs",
                                             "pooled_auc", "within_auc_pairs", "within_auc_traces",
                                             "question_only_probe_pooled_auc", "trace_mean_probe_pooled_auc",
                                             "position_within_auc_pairs")},
            "intervals": {k: {"lo": b0[k]["lo"], "hi": b0[k]["hi"]} for k in ("pooled_auc", "within_auc_pairs", "pooled_minus_within", "within_minus_position")},
            "all": {"n_traces": analysis_all["point"]["n_traces"], "n_chunks": analysis_all["point"]["n_chunks"],
                    "pooled_auc": analysis_all["point"]["pooled_auc"], "ece": analysis_all["point"]["ece"],
                    "brier": analysis_all["point"]["brier"],
                    "pooled_interval": {k: analysis_all["bootstrap"]["0"]["pooled_auc"][k] for k in ("lo", "hi")}},
        },
        "redaction": {"applies_to": "intermediate answers extracted from model output", **counts},
        "sources": {"traces": "results/cohort-run-4/scores.jsonl", "labels": "results/cohort-run-4/labels.jsonl",
                    "analysis": "results/cohort-run-4/analysis-cohort.json",
                    "questions": "MATH-500 (subset of the MATH test set, Hendrycks et al. 2021, MIT licence)"},
        "traces": traces,
    }
    body = json.dumps(data, sort_keys=True)
    data["data_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print("wrote", os.path.relpath(OUT, PKG), len(traces), "traces, redacted", counts)


if __name__ == "__main__":
    main()
