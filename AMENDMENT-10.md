# Amendment 10: retrain the probe with five seeds on MATH-train labels and test it on the stored cohort features

Written 12 Dec 2026, about 11:05 IST, before any judge call on MATH-train. PROTOCOL.md (Unrun: "Probes retrained with five seeds on MATH-train ... not in this protocol") and AMENDMENT-1 to AMENDMENT-7 are unchanged.

## Why

Every result so far uses one released probe. A within-trace AUC near 0.5 or 0.6 from one checkpoint does not say whether retraining moves it. Five seeds of the authors' own recipe on locally made labels show how far training variation moves pooled and within-trace AUC.

## Arm

- Training traces: the 1,000 released MATH-train completions of DeepSeek-R1-Distill-Qwen-1.5B (`initial_cot/DeepSeek-R1-Distill-Qwen-1.5B_math-train_rollout_temperature0.6.jsonl`, sha256 6d7c766232014dedab6d1b059a12b3131188f8481ab580fb6121fb77d93b6f74), ids 0 to 999.
- Labels: the sealed judge qwen2.5:7b-instruct-q4_K_M (digest 845dbda0...0b697e) with the sealed prompt, parsing, math-verify and merge rule, on the shared server at 127.0.0.1:11434 with `num_ctx` 8,192 (its per-request cap; the cohort labels used 32,768 on servers that allowed it). Calls are logged as in AMENDMENT-9.
- Features: `scripts/score_traces.py` unchanged (last real token, bfloat16 on MPS, stored at float16).
- Training (`scripts/amend10_train_eval.py`): the released recipe with the released probe's file-name settings, hidden 16, lr 0.001, weight decay 0.01, alpha 2.0; Adam; BCE with pos_weight = alpha times negatives over positives on the training part; batch 64; at most 200 epochs; stop after 10 epochs without a lower validation loss; keep the best state. The 80/20 split is train_test_split(random_state=42) as released, applied to trace ids instead of feature files, so no problem is in both parts. Seeds 0, 1, 2, 3 and 4 set the initial weights and batch order; the split is the same for all five. CPU, float32. Probes saved as `probes/seed-<n>.safetensors` with the released key names.
- Test: the stored cohort-run-4 features and labels of the 484 scored cohort traces. Nothing is tuned on them.

## Outputs and reading

`results/a10-retrain-1/amendment-10.json`: per seed, pooled AUC, pair-weighted and trace-weighted within-trace AUC, pooled minus within, and question-only pooled AUC, each with a problem-cluster bootstrap interval (10,000 resamples, stream 0); each seed minus the released probe on the same resampled traces; across-seed mean, standard deviation, minimum and maximum; the released probe on the same features for reference.

Reading, fixed now: the within-trace result is stable to retraining if all five seeds' within-trace intervals agree in side relative to 0.5 with the released probe's (both weightings). Seed-to-seed spread is reported as five values and their range, not as a noise estimate for other probes. Differences between seeds or against the released probe (trained on different labels and padded features) are not read causally.

## Run

`sh scripts/launch_amendment9_10.sh a10 a10-retrain-1`, detached, as in AMENDMENT-9 (label `PRT_HEAVY_GB=6`, score 8, analyze 3), receipts per attempt, resumable label phase, run record `results/a10-retrain-1.run-record.json`. Expected: about 14.7 h of judging (FINDINGS Unrun estimate), about 3 h of extraction, minutes of training.

## Exposure

Before this seal the training script was run on cohort-run-4 features as training data (private/scratch-a9a10dry, 50 resamples) to test the code; that probe was trained on the test set, its numbers mean nothing and are not reported. No MATH-train label exists. Recorded in results/exposure-ledger.md.

## Sealed under this amendment

Same seal as AMENDMENT-9: `results/freeze-amendment-9-10.json`.
