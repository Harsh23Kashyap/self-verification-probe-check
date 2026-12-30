# scripts

Run drivers. Paths are set in `common.py`; every run writes into its own `results/<run>/` directory with receipts.

- `label_traces.py`, `label_amend4.py`, `label_amend5.py`: judge labeling under the protocol and its amendments (AMENDMENT-4 timeout and retry rule, AMENDMENT-5 judge server).
- `score_traces.py`: feature extraction and probe scoring; skips ids already scored.
- `analyze.py`: pooled, within-trace and control metrics with 10,000 problem-cluster resamples.
- `run_cohort.py`, `run_amendment4.py`, `run_amendment5.py` and the `launch_*.sh` files: the sealed run chains (model jobs go through `prt heavy`).
- `run_amendment6.py`, `launch_amendment6.sh`, `score_pad.py`, `amend6_analysis.py`, `pad_check_dev.py`: AMENDMENT-6. The extras phase (controls with intervals, mixed-trace pooled AUC, rule relabel) and the padded-batch feature arm (batches of 64, no attention mask, read at position -1) in a mixed phase and a rest phase; `score_pad.py` skips traces already scored, so an interrupted phase resumes.
- `run_amendment7.py`, `amend7_analysis.py`, `rerun_pad_subset.py`: AMENDMENT-7. The whole-cohort padded-batch analysis with the completeness check corrected (the two cohort traces with no labeled chunk, 106 and 437, are not required), run into `results/pad-arm-1-a7`; and the sealed 20-trace re-extraction for the padded arm's clean rerun.
- `table9_backout.py`, `reconcile_counts.py`: the test-set positive rate implied by the paper's Table 9 (`results/table9-backout.json`) and the raw-verdict and paper-table count ledger (`results/count-ledger.json`). Light, no model.
- `power_sim.py`: the pre-seal power simulation (`results/power-sim.json`).
- `receipt.py`, `write_run_record.py`, `point_execute_record.py`: run receipts and records.
- `dev_baseline.sh`: the 12-trace development slice.
- `paired_intervals_r2.py`: fix round 2 paired intervals from stored scores (question-only minus probe pooled; padded minus last real token, trace-weighted) and the chunks-per-trace gap; writes `results/paired-intervals-r2.json` in place, so copy that file before rerunning.
- `judge_amend9_10.py`, `label_amend9_10.py`, `amend9_10_stats.py`, `amend9_analysis.py`, `amend10_train_eval.py`, `run_amendment9_10.py`, `launch_amendment9_10.sh`: AMENDMENT-9 (second judge family, re-segmentation and labels for the cohort, frozen probe) and AMENDMENT-10 (judge labels for 1,000 MATH-train traces, five probe seeds). Launch with `sh scripts/launch_amendment9_10.sh a9 <run>` or `a10 <run>`; the label phase resumes from its progress file.
- `amend8_early_exit.py`, `run_amendment8.py`: AMENDMENT-8, the early-exit replay from stored scores (the paper's first-over-threshold rule against question-only, static and trace-mean rules at matched token saving, problem-cluster intervals). `environment/.venv/bin/python scripts/run_amendment8.py --run <new run>`; a few seconds, no model call.

- `amend11_across_judges.py`, `ruling1_diagnostics.py`, `amend12_question_probe.py`, `run_amendment11_12.py`: AMENDMENT-11 (the five retrained probes scored under both judges' stored labels and features), the post hoc ruling 1 diagnostics (endpoint cross-tab, pair concentration, per-seed question-only intervals, early exit to the end of generation) and AMENDMENT-12 (a question-only probe trained on the stored end-of-question hidden states, five seeds). `environment/.venv/bin/python scripts/run_amendment11_12.py --arm a11|r1 --run <new run>` runs on CPU in a few minutes; `--arm a12` trains and goes through `PRT_HEAVY_GB=2 python3 -m prt heavy -- ...`.
Model runs need the environment in `../environment/README.md`, the judge served by Ollama on 127.0.0.1, and several hours; they are not offline steps.
