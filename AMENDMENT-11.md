# Amendment 11: the five retrained probes scored under both judges, and ruling 1 diagnostics on stored files

Written 13 Dec 2026, before any retrained probe was scored on the second judge's labels or features. PROTOCOL.md and AMENDMENT-1 to AMENDMENT-10 are unchanged; every seal in results/freeze*.json passed before this file was written.

## Why

The judge is the one factor whose paired differences exclude 0 (released probe, D 0.251 under the sealed judge against 0.158 under the second judge), yet the five AMENDMENT-10 probes were scored under the sealed judge only. Scoring them under the second judge needs no new label, feature or training: the probes, labels and features are stored.

## Arm (A11)

- Probes: `results/a10-retrain-1/probes/seed-0` to `seed-4.safetensors` as stored, and the released probe (its stored scores).
- Judge 1: `results/cohort-run-4` labels and features. Judge 2: `results/a9-judge2-1` labels and features (its own merge points). Scores are recomputed from the stored float16 features with `src/probe.py`.
- Unit: the union of cohort ids labeled by either judge, as in AMENDMENT-9.
- Per probe and judge: pooled AUC, pair-weighted and trace-weighted within-trace AUC, and D (pooled minus pair-weighted within), each with a problem-cluster percentile interval (10,000 resamples, resampling streams 0, 1 and 2; stream 0 is the reported one), and the paired difference judge 2 minus judge 1 on the same resampled traces.
- Code: `scripts/amend11_across_judges.py`, run by `scripts/run_amendment11_12.py --arm a11 --run a11-judges-1`, output `results/a11-judges-1/amendment-11.json`.

## Reading, fixed now

1. Lead: the range across judges, the smallest and largest point value over the ten retrained cells (five seeds, two judges) of each statistic, with the lowest lower bound and highest upper bound.
2. For each within-trace weighting: "above 0.5 for every retrained probe under both judges" if all ten stream-0 lower bounds exceed 0.5; "depends on the judge" if all five exceed 0.5 under one judge only; otherwise "not above 0.5 for every retrained probe under either judge".
3. D exceeds 0 across judges if all ten lower bounds exceed 0.
4. The judge effect is read only through each probe's paired interval. Neither judge is a gold standard. Differences between separately trained probes are not read causally.

## Ruling 1 diagnostics (post hoc, no reading rule)

`scripts/ruling1_diagnostics.py` (`--arm r1 --run r1-diagnostics-1`, output `results/r1-diagnostics-1/ruling1-diagnostics.json`) is hashed under this seal so its code is fixed before it runs, but its analyses were chosen after the earlier results were seen and are reported as post hoc:

- R1-a: last labeled chunk against the released final-answer field `is_correct`, on the scored cohort traces under the sealed judge, with the mixed count in each cell.
- R1-b: pairs per mixed trace, Kish's effective number of traces for pair weights, and a delta-method half-width of the pair-weighted within-trace AUC, beside the same quantities on 20 draws of the pre-seal simulation's generator (cell p_mixed 0.3, delta 0.5).
- R1-c: for the released probe and each AMENDMENT-10 seed, pooled AUC of the chunk scores minus pooled AUC of the same probe read at the end of the question, with a paired problem-cluster interval (10,000 resamples, stream 0).
- R1-d: the AMENDMENT-8 probe rule (thresholds 0.8, 0.85, 0.9) with cost and accuracy taken to the end of generation: a trace with no chunk over the threshold runs to its released final answer, costing the prompt plus the whole released completion (tokenized with the model's tokenizer; every rebuilt last-chunk prefix must match its stored token count or the script stops). Intervals as in R1-c.

## Exposure

Before this seal the AMENDMENT-10 probes had been scored only on the sealed judge's features (results/a10-retrain-1/amendment-10.json). The tokenizer check of R1-d was tried on the 12 development traces only (prefix counts matched on 12 of 12). No second-judge score of a retrained probe exists. Recorded in results/exposure-ledger.md.

## Sealed under this amendment

`results/freeze-amendment-11.json` (label `amendment-11`) hashes this file, `scripts/amend11_across_judges.py`, `scripts/ruling1_diagnostics.py`, `scripts/run_amendment11_12.py` and `tests/test_amendment11_12.py`.
