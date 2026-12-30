# Amendment 8: an early-exit replay from stored probe scores against rules that cannot rank chunks inside a trace

Written 12 Dec 2026, before its seal (`results/freeze-amendment-8.json`). PROTOCOL.md and AMENDMENT-1 to AMENDMENT-7, AMENDMENT-9 and AMENDMENT-10 are unchanged; every earlier seal passes `prt check-seal`. This amendment adds one secondary analysis. No feature is extracted, no label is made and no judge or model is called. The primary endpoint of PROTOCOL.md and every earlier endpoint and reading rule are unchanged.

## Why

The paper motivates its probe with early exit (section 5, Figure 5): stop a trace at the first chunk whose probe score exceeds a threshold, and take that chunk's intermediate answer. The study so far measures ranking (pooled and within-trace ROC-AUC), not the exit decision itself, and FINDINGS.md says early exit is not replayed. Within-trace ROC-AUC bears on early exit only in mixed traces; in a trace whose chunks are all right or all wrong, a score that only tracks the trace can stop early at no cost. This amendment replays the paper's rule on the stored scores and compares it with rules that use no within-trace order, at the same token saving.

## Data

- Scores: `results/cohort-run-4/scores.jsonl` (the released MATH probe at the last real token), restricted to the evaluation cohort of `common.cohort_ids()`: 484 scored traces, 3,425 chunks, 144 mixed traces. Labels are the sealed judge labels of PROTOCOL.md with AMENDMENT-4 and AMENDMENT-5.
- Sensitivity layout: `results/pad-arm-1/scores.jsonl` (the rebuilt padded batch layout of AMENDMENT-6, complete after AMENDMENT-7), the same 484 traces and labels; its question-only score is copied from cohort-run-4 by AMENDMENT-6.
- Tokens: `token_lengths[k]`, the prompt length in tokens at chunk k (question, template and reasoning up to the end of chunk k). Cost of a stop at chunk k is `token_lengths[k]`; the no-exit cost is the value at the last labeled chunk. The stored files hold no token count after the last labeled chunk, so savings are relative to the last labeled chunk, not to the end of generation, and are lower than the paper's measure would be.

## Rules

For trace i with chunks k = 0 to n_i - 1:

- Probe rule P(t): stop at the first chunk whose probe score is greater than t (the paper's "exceeds"); if none, stop at the last chunk.
- Static rule S(m), the paper's comparator: stop at chunk min(m, n_i) - 1, for m = 1 to the largest chunk count.
- Question-only rule Q(t): the rule P(t) fed the probe score read at the end of the question for every chunk. It stops at the first chunk if that score is greater than t, else at the last chunk. It is usable before any reasoning.
- Trace-mean rule M(t): the rule P(t) fed the mean of the trace's chunk probe scores for every chunk. It uses later chunks, so it is not a usable rule; it is the early-exit counterpart of the trace-mean control in FINDINGS.md.
- No exit: the last chunk.

Accuracy of a rule is the share of traces whose stopping chunk is labeled correct (the paper compares the selected intermediate answer with the reference). Token saving is 1 minus the sum over traces of the cost at the stopping chunk divided by the sum of the no-exit cost. Copies of a trace in a resample count once each in both sums.

Matched saving: in each resample, S* is the saving of P(t). Each blind family is read at S* along its knob path: Q and M as their threshold falls (traces switch from no exit to the first chunk in descending score, tied scores together), S as m falls from the largest chunk count to 1. Between two adjacent knob settings the accuracy is interpolated linearly, which a rule that picks one of the two settings at random reaches. This is the paper's own comparison ("when saving equivalent numbers of tokens"), done on the same resampled traces.

A consequence of the definitions, not evidence: accuracy differences between rules come only from the 144 mixed traces, because in any other trace every stopping chunk has the same label. Savings come from every trace.

## Endpoints

- E8-1 (primary of this amendment): accuracy of P(0.85) minus accuracy of Q at the saving of P(0.85). Threshold 0.85 is the paper's quoted operating point (Figure 5, "about 24% fewer tokens"), fixed here before any early-exit quantity on the cohort was computed.
- E8-2: the same against the static rule (the paper's comparator, reported for Llama 8B as up to 5 points in favour of the probe).
- E8-3: the same against the trace-mean rule (reference only, not a usable rule).
- Secondary, each with its own interval: the saving and accuracy of P(0.85), the no-exit accuracy, P(0.85) minus no exit, and E8-1 to E8-3 at thresholds 0.8 and 0.9 (the paper's other quoted thresholds); all of these again at the padded layout. Descriptive only, without intervals: counts of traces stopped before their last chunk and how many are mixed, and the accuracy and saving curves of P(t) for t = 0.05 to 0.95 in steps of 0.05 and 0.98 and of S(m) for m = 1 to 20.

## Intervals

Problem-cluster percentile bootstrap over the 484 traces, 10,000 resamples, resampling streams 0, 1 and 2 (numpy `default_rng`); every rule is evaluated on the same resampled traces, so differences are paired. Stream 0 is reported; streams 1 and 2 must agree with it within 0.01 on each bound, and any quantity where they do not is reported as unstable. Three endpoints are tested without a multiplicity correction; E8-1 is the one this amendment rests on and E8-2 and E8-3 are read as secondary.

## Reading rules

For each of E8-1 to E8-3, from the stream-0 interval:

- Lower bound above 0: the probe rule gives more accurate exits than that rule at the same token saving.
- Upper bound below 0: that rule gives more accurate exits than the probe rule at the same token saving.
- Otherwise: the probe rule is not shown to differ from that rule at the same token saving; if the whole interval lies inside -0.02 to 0.02 (2 accuracy points), the two are read as equivalent within that margin.

None of these is read as a statement about R1-Distill-Llama-8B, the model of the paper's Figure 5; this replays the rule on R1-Distill-Qwen-1.5B with this study's labels and the released probe. A difference at the padded layout is not read causally against the last-real-token layout. The blind families are read along their whole knob path at the probe's saving, which favours them slightly over a single preset knob; the probe rule gets one fixed threshold. That asymmetry is stated wherever E8 is quoted.

## Code and run

- `scripts/amend8_early_exit.py`: the rules, the matched comparison and the bootstrap; writes one JSON with exclusive create. It refuses traces whose label, score and token arrays differ in length or whose token lengths do not rise, and stops on any non-finite value.
- `scripts/run_amendment8.py --run a8-early-exit-1`: checks every `results/freeze*.json` seal (this one included), needs `results/pad-arm-1-a7.run-record.json` with exit code 0, refuses an existing run directory, runs one step `early-exit` with a receipt holding the input hashes, a progress line, and writes `results/a8-early-exit-1.run-record.json`. It is numpy arithmetic on stored scores, a few seconds, so it runs directly, not through `prt heavy`.
- `tests/test_amendment8.py`: 7 tests (the strict threshold and run-to-end, the vectorized matched comparison against a loop on four resamples, tied scores switching together, no accuracy difference when no trace is mixed, the reading rules, rejected token lengths, runner refusals). With them the suite is 74 of 74.
- A second implementation and a clean rerun belong to the validation stages and are not part of this seal.

## Exposure before the seal

Written after every within-trace and pooled ROC-AUC result of the study was known (FINDINGS.md), so the choice to do this analysis is not blind to them. Before writing it I printed the first 1,500 bytes of `results/cohort-run-4/scores.jsonl` (ids 0 to 4 and part of 5) and the first 600 bytes of `results/pad-arm-1/scores.jsonl` (id 0 and part of 3) to read their field names, which showed those traces' labels, probe scores and token lengths. The code was run before the seal only on the development slice (`results/dev/scores.jsonl`, 12 traces, 2,000 resamples, output in `private/scratch-a8dry`) and on synthetic traces for timing. No early-exit quantity of an evaluation-cohort trace was computed before the seal. Recorded in `results/exposure-ledger.md`.

## Sealed under this amendment

`results/freeze-amendment-8.json` (label `amendment-8`) hashes this file, `scripts/amend8_early_exit.py`, `scripts/run_amendment8.py` and `tests/test_amendment8.py`.
