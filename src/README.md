# src

Study code, written for this package (MIT, see `../LICENSE`). No upstream code is copied here; the released repository has no licence, so its mechanisms were reimplemented.

- `chunking.py`: splits a trace into chunks at paragraphs that hold one of the paper's seven keywords (Section 3.1, Table 3).
- `labeling.py`: judge prompt and parsing, and the merge rule (math-verify against the reference when it decides, the judge verdict otherwise).
- `features.py`: last-layer hidden state at the last real token of each chunk prefix (bfloat16 on MPS in this study).
- `probe.py`: loads the released MATH-train probe from its safetensors copy and scores features.
- `metrics.py`: pooled and within-trace ROC-AUC, ECE, Brier and the problem-cluster bootstrap.

Tests are in `../tests`; run `environment/.venv/bin/python -m pytest -q tests` from the package root.
