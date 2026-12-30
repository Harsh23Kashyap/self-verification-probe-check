# Amendment 12: a trained question-only probe against the chunk probe on pooled AUC

Written 13 Dec 2026, before any question-only probe was trained. PROTOCOL.md and AMENDMENT-1 to AMENDMENT-11 are unchanged.

## Why

Pooled AUC barely moves between the two judges, so it is the quantity least moved by the judge. Every question-only number so far reads a chunk-trained probe at the end of the question, which that probe was never trained on. A probe trained on the end-of-question state alone, with the same recipe, data and seeds, says how much of the pooled AUC a reader of the question alone can reach.

## Check before sealing

The end-of-question hidden states are stored: every `features/<id>.npz` of `results/a10-retrain-1` (MATH-train), `results/cohort-run-4` and `results/a9-judge2-1` has a `question` vector (1,536 values, float16) beside the chunk vectors.

## Arm (A12)

- Inputs: the stored `question` vectors only. Each MATH-train trace contributes its question vector once per labeled chunk, with that chunk's label, so the question probe sees the rows, labels and class weights of the AMENDMENT-10 chunk probe and differs only in its input.
- Recipe, split and seeds: AMENDMENT-10's, through `amend10_train_eval.train_one` unchanged (hidden 16, lr 0.001, weight decay 0.01, alpha 2.0, Adam, batch 64, at most 200 epochs, patience 10, best state kept; train_test_split random_state 42 over trace ids, 798 and 200; seeds 0 to 4; CPU, float32). Probes saved as `probes/question-seed-<n>.safetensors`.
- Test: the scored cohort traces under the sealed judge (primary) and under the second judge, with their stored question vectors and labels.
- Comparison: for each seed s, pooled AUC of chunk probe seed s minus pooled AUC of question probe seed s, on the same traces, with a paired problem-cluster percentile interval (10,000 resamples, stream 0). Primary endpoint: the mean over the five seeds of that difference under the sealed judge, its interval taken from the same resamples.
- Code: `scripts/amend12_question_probe.py`, run as `cd toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- <venv python> scripts/run_amendment11_12.py --arm a12 --run a12-question-probe-1`; output `results/a12-question-probe-1/amendment-12.json`.

## Reading, fixed now

- Margin: plus or minus 0.02 in pooled AUC.
- Side: "chunk probe higher" if the lower bound exceeds 0; "question-only probe higher" if the upper bound is below 0; otherwise "no detected difference".
- Equivalent within the margin only if the whole interval lies inside -0.02 to 0.02. "Chunk probe better by more than the margin" only if the lower bound exceeds 0.02.
- Stable across seeds if all five seeds give the same side. The second judge's result is reported beside the primary one and does not change the primary reading.
- Differences between separately trained probes are not read causally; seed-to-seed spread is five values, not a noise estimate.

## Exposure

No question-only probe has been trained and no MATH-train question vector has been used for training. Recorded in results/exposure-ledger.md.

## Sealed under this amendment

`results/freeze-amendment-12.json` (label `amendment-12`) hashes this file, `scripts/amend12_question_probe.py`, `scripts/amend10_train_eval.py`, `scripts/run_amendment11_12.py` and `tests/test_amendment11_12.py`.
