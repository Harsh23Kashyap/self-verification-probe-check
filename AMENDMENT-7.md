# Amendment 7: the corrected completeness check for the AMENDMENT-6 whole-cohort analysis, and a sealed 20-trace clean rerun of the pad arm

Written 12 Dec 2026, before its seal (`results/freeze-amendment-7.json`). PROTOCOL.md and AMENDMENT-1 to AMENDMENT-6 are unchanged; `prt check-seal` passes for all four earlier seals. This amendment changes the analysis only. No feature is re-extracted for the analysis, no label is remade and no judge is called. The endpoints A6-1 to A6-3 and the reading rules of AMENDMENT-6 are unchanged.

## What failed

The AMENDMENT-6 chain (`results/pad-arm-1`) ran every step with exit 0 except the last. `progress.jsonl`: extract-mixed 0 (27,840.8 s), analyze-mixed 0 (286.6 s), extract-rest 0 (16,250.5 s), analyze-all 0 (271.7 s), analyze-cohort 0 (301.0 s), analyze-full 1 (0.2 s, 12 Dec 06:35:17 IST). The analyze-full receipt's stderr reads `pad arm lacks 2 traces of the full set`, and no `amendment-6-full.json` was written.

## Diagnosis

`scripts/amend6_analysis.py --stage full` requires every id of the evaluation cohort in the pad arm: `missing = sorted(ids - pad_ids)` with `ids = cohort`, the 486 ids of `common.cohort_ids()`. Two cohort traces, 106 and 437, end with no labeled chunk. PROTOCOL.md says such traces drop out by construction, and FINDINGS.md reports 486 cohort traces with 484 scored. Neither arm has a row for them: `results/cohort-run-4/scores.jsonl` has 498 ids and `results/pad-arm-1/scores.jsonl` has the same 498, so the cohort ids missing from each are the same two, 106 and 437. The check therefore fails on any complete pad arm. The mixed stage was not affected, because its id set is built from scored rows. This is a defect in the sealed analysis, not a gap in the extraction.

## Correction

`scripts/amend7_analysis.py` replaces the check and nothing else. The pad arm must hold every cohort trace that cohort-run-4 scored (484) and no trace that cohort-run-4 did not score; either failure stops the script. After the check it runs the sealed `full` branch line for line, calling the sealed functions of `amend6_analysis.py` (`arrays`, `one_arm`, `paired`, `rule_arm`) with the same id set the sealed code passes them (the 486 cohort ids, of which the two unscored ones contribute no chunk). The output adds a `completeness` block with these counts and names AMENDMENT-7.md as its amendment and AMENDMENT-6.md as the source of its endpoints. Intervals are as in AMENDMENT-6: problem-cluster percentile bootstrap, 10,000 resamples, resampling streams 0, 1 and 2, copies never pair; stream 0 is reported and the other two must agree within 0.01 on each bound.

Run, in a new directory, so the failed output stays: `environment/.venv/bin/python scripts/run_amendment7.py --run pad-arm-1-a7`. The runner checks all five seals, needs the pad-arm-1 receipts extract-mixed and extract-rest with exit 0 and analyze-full with exit 1, refuses if `results/pad-arm-1/amendment-6-full.json` exists or the run directory exists, runs one step `analyze-full` with a receipt (input hashes of the pad-arm-1 scores and the cohort-run-4 scores and labels) and a progress line, and writes `results/pad-arm-1-a7.run-record.json`. The step is numpy statistics on stored scores (about 5 minutes), so it runs directly, not through `prt heavy`. `results/pad-arm-1` is not edited.

## Sealed clean-rerun subset

The full re-extraction took about 12.2 hours (44,091 s over the two extract steps) and is not repeated. The clean rerun of the pad arm re-extracts a subset instead:

- Subset: the 144 mixed evaluation-cohort traces sorted by id, numpy `default_rng(2917)`, 20 drawn without replacement: 3, 8, 19, 26, 83, 88, 136, 162, 174, 225, 232, 250, 262, 273, 323, 333, 381, 434, 451, 490 (154 chunks, 1,097,771 prompt tokens; about 0.9 hours at the pad-arm-1 rate). The ids were drawn from the seed before this file was written; for sizing I read their token lengths and per-trace seconds in pad-arm-1, not their scores.
- Script: `scripts/rerun_pad_subset.py --out results/pad-subset-rerun-1`, run in a fresh uv venv built from `environment/uv.lock` through `prt heavy` with `PRT_HEAVY_GB=8`. It uses the sealed AMENDMENT-6 extraction code unchanged and writes `scores.jsonl`, features and `compare.json`.
- Comparison: token lengths, pads and batch cells must be equal on every chunk. Probe scores are compared exactly; the count of traces with bit-equal scores and the largest absolute probe and feature differences are reported. Pooled AUC and pair-weighted within-trace AUC on the 20 traces are computed for both runs. If the scores are not bit-equal, PROTOCOL.md's rerun tolerance is the pass line (the two AUCs agree within 0.005), and the result is reported as "within tolerance", not "exact".
- The full analysis is rerun on the stored pad-arm-1 scores (a second run of `scripts/amend7_analysis.py` into a new directory) and compared field by field with `compare_rerun_a6.py`. Same code, inputs and resampling streams, so equal results there show reproducibility of the analysis, not of the features.

## Exposure after the AMENDMENT-6 seal

Before writing this file I read the analyze-cohort receipt of pad-arm-1, whose stdout prints the sealed `analyze.py` summary of the pad arm on the cohort: pooled AUC 0.796, pair-weighted within-trace AUC 0.573, trace-weighted 0.624, 484 traces, 3,425 chunks. I did not open `analysis-all.json` or `analysis-cohort.json`. The correction is a completeness check that can only pass or stop the script, and it changes no metric, id set, interval or reading rule, so the exposure cannot steer a result. Recorded in `results/exposure-ledger.md`.

## Sealed under this amendment

`results/freeze-amendment-7.json` (label `amendment-7`) hashes this file, `scripts/amend7_analysis.py`, `scripts/run_amendment7.py`, `scripts/rerun_pad_subset.py` and `tests/test_amendment7.py`. Tests: 60 of 60 pass (54 earlier plus 6 new: a complete arm with unscored cohort traces passes, a missing scored cohort trace fails, a trace unscored in cohort-run-4 fails, the seal refusal, the runner's directory and receipt refusals, and the subset list).
