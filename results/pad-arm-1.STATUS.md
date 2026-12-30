# results/pad-arm-1: incomplete run (AMENDMENT-6, padded batch layout)

Written 12 Dec 2026, about 02:20 IST. Read this before using any file in `results/pad-arm-1/`.

- Mixed phase (the 144 evaluation-cohort traces with both classes): complete. `extract-mixed` and `analyze-mixed` exited 0 (receipts in `receipts/`, lines in `progress.jsonl`). `amendment-6-mixed.json` holds A6-1, and A6-2 and A6-3 on these traces. A second implementation passed on it: `results/amendment-6-pad-mixed-validation.json`, 52 of 52 checks, 6 of 6 planted corruptions rejected. It read only the first 144 lines of `scores.jsonl`.
- Rest phase (the other 354 labeled traces): incomplete. It was stopped by a laptop reboot on 11 Dec after 14 traces, with no receipt, and resumed in the same directory on 12 Dec at 01:54 IST by `scripts/resume_pad_arm_rest.sh`. Until `results/pad-arm-1.run-record.json` exists, lines after line 144 of `scores.jsonl` and the matching `features/*.npz` are partial, and the last line may be cut off in a copy taken while the run writes. `amendment-6-full.json`, `analysis-cohort.json` and `analysis-all.json` do not exist yet.
- State before the resume: `results/pad-arm-1.resume.json`. No clean rerun of this arm has been run.
