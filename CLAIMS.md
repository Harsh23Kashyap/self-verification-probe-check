# Claims

Every sentence and number that may appear on the site or in the email. Each claim lists its evidence label and the file and JSON pointer each number is read from. `validate/check_claims.py` re-reads every display value from its pointer and checks that this file holds each claim text verbatim.

Intervals are 95% problem-cluster bootstrap percentile intervals (10,000 resamples, resampling stream 0). Chance is 0.5 for every AUC. Numbers marked descriptive have no interval and support no conclusion on their own. The intervals for the controls (C5, C7, C12, C21, C22) were added by AMENDMENT-6, written and hash-sealed before they were computed; their point values were known before.

## Fix round 3 results (13 Dec 2026): the retrained probes under both judges, a trained question-only probe, ruling 1 diagnostics

C50 to C52 come from AMENDMENT-11 (the five AMENDMENT-10 probes scored on both judges' stored labels and features), C53 and C54 from AMENDMENT-12 (a question-only probe trained with the same recipe, split and seeds), and C55 to C58 from the ruling 1 diagnostics, whose code is hashed under the AMENDMENT-11 seal but whose analyses were chosen after earlier results were seen, so they are post hoc. AMENDMENT-11 and AMENDMENT-12 were each hash-sealed before their run. C59 gives the second implementations and downstream reruns. C41, C42, C44, C46, C48, C49, C26 and C37 were reworded in this round; their numbers and evidence are unchanged.

### C50

Scored under both judges, the five retrained probes give a pooled AUC of 0.857 to 0.867, a pair-weighted within-trace AUC of 0.563 to 0.672 and a trace-weighted within-trace AUC of 0.620 to 0.721 (ten probe and judge cells; chance 0.5). Pooled minus pair-weighted within-trace AUC ranges from 0.194 to 0.300, with means of 0.283 under the sealed judge and 0.204 under the second judge.

Label: actual local execution.

Evidence:
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_auc/retrained_min`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_auc/retrained_max`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/within_auc_pairs/retrained_min`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/within_auc_pairs/retrained_max`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/within_auc_traces/retrained_min`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/within_auc_traces/retrained_max`
- `AMENDMENT-11.md`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_minus_within/retrained_min`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_minus_within/retrained_max`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_minus_within/judge1_mean`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_minus_within/judge2_mean`

### C51

By AMENDMENT-11's sealed reading rule, both within-trace weightings are above 0.5 for every retrained probe under both judges: the lowest of the ten lower bounds is 0.507 pair-weighted and 0.565 trace-weighted. All ten intervals of pooled minus within-trace AUC exclude 0, the lowest lower bound being 0.136.

Label: actual local execution.

Evidence:
- `AMENDMENT-11.md`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/within_auc_pairs/retrained_lowest_lower_bound`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/within_auc_traces/retrained_lowest_lower_bound`
- `results/a11-judges-1/amendment-11.json#/across_judges_range/pooled_minus_within/retrained_lowest_lower_bound`

### C52

The judge changes the within-trace number and not the pooled one. Second judge minus sealed judge, paired for each retrained probe: no seed's pooled interval excludes 0; the pair-weighted within-trace interval excludes 0 for 4 of 5 seeds (seed 0 gives 0.062, -0.005 to 0.137), the trace-weighted one for 3 of 5, and pooled minus within for 4 of 5.

Label: actual local execution.

Evidence:
- `AMENDMENT-11.md`
- `results/a11-judges-1/amendment-11.json#/reading/judge_effect/seed0/within_auc_pairs/point`
- `results/a11-judges-1/amendment-11.json#/reading/judge_effect/seed0/within_auc_pairs/lo`
- `results/a11-judges-1/amendment-11.json#/reading/judge_effect/seed0/within_auc_pairs/hi`

### C53

A question-only probe trained with the same recipe, split (798 training and 200 validation traces) and five seeds, on the hidden state at the end of the question alone, reaches a pooled AUC of 0.828 on the 3,425 cohort chunks, against 0.861 for the chunk probe. The chunk probe is higher by 0.033 (95% paired interval 0.008 to 0.061), and every seed gives the same side (0.032 to 0.035).

Label: actual local execution.

Evidence:
- `results/a12-question-probe-1/amendment-12.json#/train/traces`
- `results/a12-question-probe-1/amendment-12.json#/val/traces`
- `results/a12-question-probe-1/amendment-12.json#/primary/question_probe_pooled_auc`
- `results/a12-question-probe-1/amendment-12.json#/judges/j1/chunks`
- `results/a12-question-probe-1/amendment-12.json#/primary/chunk_pooled_auc`
- `results/a12-question-probe-1/amendment-12.json#/primary/chunk_minus_question`
- `PROTOCOL.md`
- `results/a12-question-probe-1/amendment-12.json#/primary/interval/lo`
- `results/a12-question-probe-1/amendment-12.json#/primary/interval/hi`
- `results/a12-question-probe-1/amendment-12.json#/judges/j1/per_seed/3/chunk_minus_question`
- `results/a12-question-probe-1/amendment-12.json#/judges/j1/per_seed/1/chunk_minus_question`

### C54

By AMENDMENT-12's sealed rule the chunk probe is higher, but it is neither equivalent to the question-only probe within the 0.02 margin nor better by more than 0.02, because the lower bound of 0.008 sits between 0 and 0.02. Under the second judge the difference is 0.064 (0.039 to 0.092); it is reported beside the primary and does not change its reading.

Label: actual local execution.

Evidence:
- `AMENDMENT-12.md`
- `results/a12-question-probe-1/amendment-12.json#/primary/interval/lo`
- `results/a12-question-probe-1/amendment-12.json#/judges/j2/seed_mean/chunk_minus_question`
- `results/a12-question-probe-1/amendment-12.json#/judges/j2/seed_mean/interval/lo`
- `results/a12-question-probe-1/amendment-12.json#/judges/j2/seed_mean/interval/hi`

### C55

The replay's no-exit accuracy of 0.727 scores each trace by its last labeled chunk, which is right in 352 of 484 traces; the released final answer is right in 396 of 484 (0.818), and in 411 of all 500. The two disagree on 62 traces: 53 end on a wrong chunk with a right final answer (24 of them mixed) and 9 the other way (3 mixed). Post hoc, no reading rule.

Label: actual local execution.

Evidence:
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/point/no_exit_accuracy`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/last_chunk_right`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/final_right`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/no_exit_accuracy_final_answer`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/released_final_right/all`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/released_final_right/of`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/disagree`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/cells/last_wrong__final_right/traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/cells/last_wrong__final_right/mixed`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/cells/last_right__final_wrong/traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-a/cells/last_right__final_wrong/mixed`

### C56

Within-trace pairs are concentrated in a few traces: the 144 mixed traces hold 3,892 pairs, a median of 8 and at most 609 per trace, with 59% of all pairs in the busiest tenth of the traces. The pair weights amount to 22.3 effective traces (design effect 6.46), against 139.9 in the pre-seal simulation's generator, which is why the observed half-width is 0.086 against the simulated 0.036. Post hoc, no reading rule.

Label: actual local execution.

Evidence:
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/mixed_traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/pairs/total`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/pairs/median`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/pairs/max`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/pairs/share_of_pairs_in_top_10pct_traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/kish_effective_traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/design_effect`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/simulation_generator/kish_effective_traces`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/observed/linearised_halfwidth`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-b/simulation_generator/linearised_halfwidth`

### C57

Against the same probe read at the end of the question, the chunk scores are higher in pooled AUC by 0.029 (-0.003 to 0.064) for the released probe and by 0.083 to 0.206 for the five retrained probes, each of whose paired intervals lies above 0 (lowest lower bound 0.044). Post hoc, no reading rule.

Label: actual local execution.

Evidence:
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-c/released/chunk_minus_question`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-c/released/interval/lo`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-c/released/interval/hi`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-c/seed4/chunk_minus_question`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-c/seed2/chunk_minus_question`
- `AMENDMENT-11.md`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-c/seed4/interval/lo`

### C58

Taken to the end of generation (12% of generated tokens come after the last labeled chunk), the probe rule at threshold 0.85 saves 0.201 (0.166 to 0.241) of the tokens at accuracy 0.733, against 0.818 with no exit, a difference of -0.085 (-0.114 to -0.058). Stopped traces are scored by their chunk label and the rest by the released final answer, so part of that drop comes from mixing the two label sources. The paper reports about 24% fewer tokens at no loss of accuracy at this threshold on R1-Distill-Llama-8B. Post hoc, no reading rule.

Label: actual local execution.

Evidence:
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/share_of_generation_after_last_labeled_chunk`
- `AMENDMENT-8.md`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/point/saving`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/intervals/saving/lo`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/intervals/saving/hi`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/point/accuracy`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/no_exit_accuracy_final_answer`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/point/accuracy_minus_no_exit`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/intervals/accuracy_minus_no_exit/lo`
- `results/r1-diagnostics-1/ruling1-diagnostics.json#/R1-d/thresholds/0.85/intervals/accuracy_minus_no_exit/hi`
- `GAP.md`

### C59

Second implementations recomputed AMENDMENT-11 (402 of 402 checks, 7 of 7 planted corruptions rejected), AMENDMENT-12 (105 of 105, 8 of 8) and the ruling 1 diagnostics (110 of 110, 7 of 7). Downstream reruns in a fresh environment, starting from the stored labels, features and probes, matched on 1,149, 228 and 132 fields with a largest difference of 0.0, and the five question-only probes retrained byte-identical.

Label: separately implemented local validation.

Evidence:
- `results/amendment-11-validation.json#/checks`
- `results/amendment-11-validation.json#/corruption_tests`
- `results/amendment-12-validation.json#/checks`
- `results/amendment-12-validation.json#/corruption_tests`
- `results/ruling1-validation.json#/checks`
- `results/amendment-11-rerun.json#/n_compared`
- `results/amendment-12-rerun.json#/n_compared`
- `results/ruling1-rerun.json#/n_compared`
- `results/amendment-12-rerun.json#/max_abs_difference`

## Fix round 2 results (13 Dec 2026): five retrained probes, a second judge, early exit

C41 to C44 come from AMENDMENT-10 (five-seed retraining), C45 to C47 and C40 from AMENDMENT-9 (second judge family), C48 and C49 from AMENDMENT-8 (early-exit replay). Each amendment was hash-sealed before its run. Each result has a second implementation (results/amendment-8-validation.json, results/amendment-9-validation.json, results/amendment-10-r2-validation.json) and a downstream rerun in a fresh environment (results/amendment-8-rerun.json, results/amendment-9-rerun.json, results/amendment-10-rerun.json). A downstream rerun starts from frozen intermediates: AMENDMENT-8 from the stored scores, AMENDMENT-9 from the stored labels and features, AMENDMENT-10 from the stored labels and features, retraining the probes. Each matched with a largest difference of 0.0. No judge call and no feature extraction was repeated. Differences between judges, seeds or layouts are read only through their paired intervals and never causally.

### C41

Five probes retrained with the authors' training recipe, on local labels and last-real-token features (seeds 0 to 4, 1,000 locally labeled MATH-train traces), reach a pooled AUC of 0.861 on average (standard deviation 0.003 across seeds) on the same 3,425 cohort chunks, but a within-trace AUC of 0.578 pair-weighted (seed range 0.563 to 0.590) and 0.625 trace-weighted (0.620 to 0.634); pooled minus within is 0.283 (0.271 to 0.300), so the gap between pooled and within-trace AUC is there for every retrained probe.

Label: actual local execution.

Evidence:
- `AMENDMENT-10.md`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/pooled_auc/mean`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/pooled_auc/sd`
- `results/a10-retrain-1/amendment-10.json#/released_probe/point/n_chunks`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/within_auc_pairs/mean`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/within_auc_pairs/min`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/within_auc_pairs/max`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/within_auc_traces/mean`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/within_auc_traces/min`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/within_auc_traces/max`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/pooled_minus_within/mean`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/pooled_minus_within/min`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/pooled_minus_within/max`

### C42

For every retrained probe the 95% interval of pooled minus within-trace AUC excludes 0 (lower bounds 0.202 to 0.240). The pair-weighted within-trace lower bounds are 0.507 to 0.520 for the retrained probes and 0.491 for the released probe; the trace-weighted ones are 0.564 to 0.576 against 0.562. AMENDMENT-10's sealed rule calls the trace-weighted result stable to retraining and the pair-weighted one not, a change in which side of 0.5 the lower bound falls on, not a detected change in performance.

Label: actual local execution.

Evidence:
- `AMENDMENT-10.md`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/seed3/pooled_minus_within/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/seed2/pooled_minus_within/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/seed1/within_auc_pairs/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/seed0/within_auc_pairs/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/released/within_auc_pairs/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/seed0/within_auc_traces/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/seed4/within_auc_traces/lo`
- `results/a10-retrain-1/amendment-10.json#/bootstrap_0/released/within_auc_traces/lo`
- `PROTOCOL.md`

### C43

Read at the end of the question, before any reasoning, the retrained probes give a pooled AUC of 0.725 on average but 0.657 to 0.779 across the five seeds, against 0.809 for the released probe; these are point values with no interval (descriptive).

Label: actual local execution.

Evidence:
- `results/a10-retrain-1/amendment-10.json#/across_seeds/question_only_pooled_auc/mean`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/question_only_pooled_auc/min`
- `results/a10-retrain-1/amendment-10.json#/across_seeds/question_only_pooled_auc/max`
- `results/a10-retrain-1/amendment-10.json#/released_probe/point/question_only_pooled_auc`

### C44

The first second implementation of AMENDMENT-10 failed 1 of 200 checks: training trace 411 has one chunk with neither a math-verify decision nor a judge verdict, which the sealed code leaves unlabeled. Corrected, it passed 201 of 201 checks with 6 of 6 planted corruptions rejected, and a downstream rerun of training and analysis from the stored labels and features matched on 298 of 298 fields with byte-identical probes.

Label: separately implemented local validation.

Evidence:
- `results/amendment-10-validation.json`
- `results/amendment-10-validation.json#/checks`
- `results/amendment-10-r2-validation.json`
- `results/amendment-10-r2-validation.json#/checks`
- `results/amendment-10-r2-validation.json#/corruption_tests`
- `results/amendment-10-rerun.json#/n_compared`

### C45

Under a second judge from another model family (gemma2 9B instruct, 4-bit), only 101 of the 144 traces that were mixed under the first judge stay mixed. The second judge finds 217 mixed traces, 116 of them new, and splits the cohort into 4,754 merged chunks against 3,425; where both judges mark a chunk as reaching a result (2,129 chunks), they agree on its label for 0.866.

Label: actual local execution.

Evidence:
- `AMENDMENT-9.md`
- `results/a9-judge2-1/amendment-9.json#/mixed/judge1_mixed_still_mixed`
- `results/a9-judge2-1/amendment-9.json#/mixed/judge1`
- `results/a9-judge2-1/amendment-9.json#/mixed/judge2`
- `results/a9-judge2-1/amendment-9.json#/mixed/judge2_only`
- `results/a9-judge2-1/amendment-9.json#/point/judge2/n_chunks`
- `results/a9-judge2-1/amendment-9.json#/point/judge1/n_chunks`
- `results/a9-judge2-1/amendment-9.json#/merge_points/answered_by_both`
- `results/a9-judge2-1/amendment-9.json#/merge_points/label_agreement_where_both`

### C46

With the released probe on the second judge's labels, within-trace AUC is 0.679 pair-weighted (95% interval 0.626 to 0.729) and 0.683 trace-weighted (0.644 to 0.722), against 0.587 and 0.620 under the first judge, while pooled AUC is 0.837 against 0.838. Both lower bounds are above 0.5 under the second judge too. The two judges share the window prompt, the merge rule and math-verify, so this is not a test against an independent labeling; the size depends on the judge: paired second minus first judge intervals are 0.015 to 0.186 pair-weighted and 0.004 to 0.123 trace-weighted.

Label: actual local execution.

Evidence:
- `results/a9-judge2-1/amendment-9.json#/point/judge2/within_auc_pairs`
- `PROTOCOL.md`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2/within_auc_pairs/lo`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2/within_auc_pairs/hi`
- `results/a9-judge2-1/amendment-9.json#/point/judge2/within_auc_traces`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2/within_auc_traces/lo`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2/within_auc_traces/hi`
- `results/a9-judge2-1/amendment-9.json#/point/judge1/within_auc_pairs`
- `results/a9-judge2-1/amendment-9.json#/point/judge1/within_auc_traces`
- `results/a9-judge2-1/amendment-9.json#/point/judge2/pooled_auc`
- `results/a9-judge2-1/amendment-9.json#/point/judge1/pooled_auc`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2_minus_judge1/within_auc_pairs/lo`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2_minus_judge1/within_auc_pairs/hi`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2_minus_judge1/within_auc_traces/lo`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2_minus_judge1/within_auc_traces/hi`
- `AMENDMENT-9.md`

### C47

Under the second judge, pooled minus pair-weighted within-trace AUC is 0.158 (0.103 to 0.216), against 0.251 under the first judge: smaller, and still above 0.10.

Label: actual local execution.

Evidence:
- `results/a9-judge2-1/amendment-9.json#/point/judge2/pooled_minus_within`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2/pooled_minus_within/lo`
- `results/a9-judge2-1/amendment-9.json#/bootstrap/0/judge2/pooled_minus_within/hi`
- `results/a9-judge2-1/amendment-9.json#/point/judge1/pooled_minus_within`
- `PROTOCOL.md`

### C48

Replaying the paper's early-exit rule at threshold 0.85 on the stored scores of 484 traces saves 0.152 (0.124 to 0.185) of the tokens up to the last labeled chunk at accuracy 0.715 (0.674 to 0.754). Against a rule fed only the score read at the end of the question, taken at the same saving, there is no detected difference: probe minus question-only accuracy is -0.002 (-0.025 to 0.020), and that interval does not meet the sealed plus or minus 0.02 equivalence. The blind rule may pick its setting at the probe's saving, which favours it slightly.

Label: actual local execution.

Evidence:
- `AMENDMENT-8.md`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/n_traces`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/point/probe_saving`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/intervals/0/probe_saving/lo`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/intervals/0/probe_saving/hi`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/point/probe_accuracy`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/intervals/0/probe_accuracy/lo`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/thresholds/0.85/intervals/0/probe_accuracy/hi`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/endpoints/E8-1/point`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/endpoints/E8-1/interval/lo`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/endpoints/E8-1/interval/hi`

### C49

Against the paper's own comparator, stopping after a fixed number of chunks, the probe rule's accuracy difference at the same saving is -0.001 (-0.029 to 0.025). The early-exit replay passed a second implementation (621 of 621 checks, 9 of 9 planted corruptions rejected) and a downstream rerun from the stored scores that matched on 806 of 806 fields.

Label: separately implemented local validation.

Evidence:
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/endpoints/E8-2/point`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/endpoints/E8-2/interval/lo`
- `results/a8-early-exit-1/amendment-8.json#/last_real_token/endpoints/E8-2/interval/hi`
- `results/amendment-8-validation.json#/n_checks`
- `results/amendment-8-validation.json#/corruption_tests`
- `results/amendment-8-rerun.json#/n_compared`

## Lead evidence and fix round 2 (12 Dec 2026)

C36 leads with both within-trace weightings. C21 is the trace-mean control, promoted to lead evidence. C37, C38 and C39 come from `scripts/paired_intervals_r2.py` on stored scores (results/paired-intervals-r2.json); their intervals were computed after the point values were known and no sealed rule covers them; a second implementation recomputed them (results/paired-intervals-r2-validation.json, 62 of 62 checks). C40 records how the AMENDMENT-9 run record was written.

### C36

Inside a trace the released probe ranks a right chunk above a wrong one at 0.587 when each pair counts equally (95% interval 0.491 to 0.662) and at 0.620 when each of the 144 mixed traces counts equally (0.562 to 0.678), against a pooled AUC of 0.838 (0.810 to 0.862) over the same 3,425 chunks; chance is 0.5.

Label: actual local execution.

Evidence:
- `results/cohort-run-4/analysis-cohort.json#/point/within_auc_pairs`
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/hi`
- `results/amendment-6-extras.json#/current_arm_cohort/within_auc_traces/point`
- `results/amendment-6-extras.json#/current_arm_cohort/traces_with_both_classes`
- `results/amendment-6-extras.json#/current_arm_cohort/within_auc_traces/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_cohort/within_auc_traces/ci/0/hi`
- `results/cohort-run-4/analysis-cohort.json#/point/pooled_auc`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/pooled_auc/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/pooled_auc/hi`
- `results/cohort-run-4/analysis-cohort.json#/point/n_chunks`

### C21

Giving every chunk its trace's mean probe score, which uses the trace's later chunks and cannot rank chunks inside a trace, gives a pooled AUC of 0.860 (95% interval 0.828 to 0.887), 0.022 above the probe's own chunk scores (paired interval 0.011 to 0.033): a score with no within-trace ranking beats the chunk scores on the pooled metric.

Label: actual local execution.

Evidence:
- `results/amendment-6-extras.json#/current_arm_cohort_controls/trace_mean_pooled_auc/point`
- `PROTOCOL.md`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/trace_mean_pooled_auc/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/trace_mean_pooled_auc/ci/0/hi`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/trace_mean_minus_probe_pooled_auc/point`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/trace_mean_minus_probe_pooled_auc/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/trace_mean_minus_probe_pooled_auc/ci/0/hi`
- `AMENDMENT-6.md`

### C37

Question-only minus the released probe's pooled AUC is -0.029 (95% paired interval -0.064 to 0.003), so the released probe's chunk scores are not shown to beat the same probe read at the end of the question, before any reasoning token. This interval was computed in fix round 2 after the point values were known; no sealed rule covers it.

Label: actual local execution.

Evidence:
- `results/paired-intervals-r2.json#/point_differences/question_only_minus_probe_pooled`
- `PROTOCOL.md`
- `results/paired-intervals-r2.json#/streams/0/question_only_minus_probe_pooled/lo`
- `results/paired-intervals-r2.json#/streams/0/question_only_minus_probe_pooled/hi`

### C38

Padded layout minus last real token, trace-weighted within-trace AUC: 0.004 (95% paired interval -0.053 to 0.062) on the same resamples, so no difference is detected. This interval was computed in fix round 2 after the point values were known.

Label: actual local execution.

Evidence:
- `results/paired-intervals-r2.json#/point_differences/padded_minus_last_real_within_traces`
- `PROTOCOL.md`
- `results/paired-intervals-r2.json#/streams/0/padded_minus_last_real_within_traces/lo`
- `results/paired-intervals-r2.json#/streams/0/padded_minus_last_real_within_traces/hi`

### C39

The local segmentation gives 7.15 chunks per trace on all 500 traces (3,562 chunks on 498 scored traces) and 7.08 in the cohort, against 8.26 in the paper's test set (4,089 chunks on 495 problems, Table 4), about 13% fewer per trace. This is the most concrete sign that the local segmentation differs from the authors'.

Label: released-output replay.

Evidence:
- `results/paired-intervals-r2.json#/chunk_gap/ours_chunks_per_trace`
- `results/paired-intervals-r2.json#/chunk_gap/ours_chunks`
- `results/paired-intervals-r2.json#/chunk_gap/ours_traces_scored`
- `results/paired-intervals-r2.json#/chunk_gap/cohort_chunks_per_trace`
- `results/paired-intervals-r2.json#/chunk_gap/paper_chunks_per_trace`
- `results/paired-intervals-r2.json#/chunk_gap/paper_chunks`
- `results/paired-intervals-r2.json#/chunk_gap/paper_problems`
- `results/paired-intervals-r2.json#/chunk_gap/fewer_per_trace_fraction`

### C40

AMENDMENT-9 ran to exit 0. Its run record was written outside the launcher, after the launcher's chain shell had been stopped while the score phase kept running; a relaunch of the chain was refused with exit 2 because its label phase had already finished, and that exit-2 record is kept aside as results/a9-judge2-1.run-record.relaunch-rc2-orchestrator.json. One of 1,044 second-judge windows failed.

Label: authored diagnostic.

Evidence:
- `results/a9-judge2-1.run-record.json#/exit_code`
- `results/a9-judge2-1.run-record.relaunch-rc2-orchestrator.json#/exit_code`
- `results/a9-judge2-1/amendment-9.json#/judge2_windows`

## Primary result (evaluation cohort, 486 traces, 484 scored)

### C1

On 484 scored MATH-500 traces of the evaluation cohort (3,425 labeled chunks), the released probe's within-trace ROC-AUC is 0.587 (95% problem-cluster interval 0.491 to 0.662), against a pooled ROC-AUC of 0.838 (0.810 to 0.862); chance is 0.5 for both.

Label: actual local execution.

Evidence:
- `results/cohort-run-4/analysis-cohort.json#/point/n_traces`
- `results/cohort-run-4/analysis-cohort.json#/point/n_chunks`
- `results/cohort-run-4/analysis-cohort.json#/point/within_auc_pairs`
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/hi`
- `results/cohort-run-4/analysis-cohort.json#/point/pooled_auc`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/pooled_auc/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/pooled_auc/hi`

### C20

The within-trace interval runs from 0.491 to 0.662, so this design cannot tell a within-trace AUC at chance, 0.5, from one of about 0.66.

Label: actual local execution.

Evidence:
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/hi`
- `PROTOCOL.md`

### C7

Weighting each of the 144 mixed traces equally instead of each right-wrong pair, the within-trace AUC is 0.620 (95% interval 0.562 to 0.678), which excludes chance; the pair-weighted 0.587 gives more weight to traces with more right-wrong pairs.

Label: actual local execution.

Evidence:
- `results/amendment-6-extras.json#/current_arm_cohort/traces_with_both_classes`
- `results/amendment-6-extras.json#/current_arm_cohort/within_auc_traces/point`
- `PROTOCOL.md`
- `results/amendment-6-extras.json#/current_arm_cohort/within_auc_traces/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_cohort/within_auc_traces/ci/0/hi`
- `results/cohort-run-4/analysis-cohort.json#/point/within_auc_pairs`
- `AMENDMENT-6.md`
- `results/amendment-6-validation.json#/passed`

### C2

The primary endpoint D, pooled minus within-trace AUC, is 0.251 (95% interval 0.168 to 0.352) and meets outcome rule b of the locally hash-sealed protocol (within-trace interval includes 0.5, D lower bound above 0.10). Because within-trace pairs are 0.13% of all right-versus-wrong pairs, the pooled AUC is almost entirely a comparison across traces, and D restates the two AUCs rather than adding a third result.

Label: actual local execution.

Evidence:
- `results/cohort-run-4-validation.json#/recomputed/analysis-cohort.json/D`
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/pooled_minus_within/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/pooled_minus_within/hi`
- `results/cohort-run-4/analysis-cohort.json#/point/within_pair_fraction`
- `results/cohort-run-4-validation.json#/recomputed/analysis-cohort.json/outcome_rule`

### C3

Resampling streams 1 and 2 give the same outcome: D lower bounds 0.171 and 0.170, within-trace intervals 0.493 to 0.658 and 0.493 to 0.660.

Label: actual local execution.

Evidence:
- `results/cohort-run-4/analysis-cohort.json#/bootstrap`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/1/pooled_minus_within/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/2/pooled_minus_within/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/1/within_auc_pairs/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/1/within_auc_pairs/hi`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/2/within_auc_pairs/hi`

### C13

H1 is not supported: it needed the lower bound of the pair-weighted within-trace interval above 0.5, and that bound is 0.491. The trace-weighted lower bound, 0.562, is above 0.5, so this is not evidence that the within-trace signal is zero.

Label: actual local execution.

Evidence:
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_auc_pairs/lo`

### C27

The bar item of more seeds than the paper is met by AMENDMENT-10: five fresh probe trainings with seeds 0 to 4. The three resampling streams are bootstrap streams, not model seeds, and the judge runs at temperature 0.

Label: actual local execution.

Evidence:
- `AMENDMENT-10.md`

## Controls and secondary measures

### C4

Within-trace pairs are 3,892 of 2,931,900 right-versus-wrong chunk pairs (0.13%), from 144 traces that contain both a right and a wrong chunk.

Label: actual local execution.

Evidence:
- `results/cohort-run-4/analysis-cohort.json#/point/within_pairs`
- `results/cohort-run-4/analysis-cohort.json#/point/all_pairs`
- `results/cohort-run-4/analysis-cohort.json#/point/within_pair_fraction`
- `results/cohort-run-4/analysis-cohort.json#/point/traces_with_both_classes`

### C5

The released probe applied to the hidden state at the end of the question, before any reasoning token, reaches a pooled AUC of 0.809 (95% interval 0.770 to 0.842).

Label: actual local execution.

Evidence:
- `results/amendment-6-extras.json#/current_arm_cohort_controls/question_only_pooled_auc/point`
- `PROTOCOL.md`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/question_only_pooled_auc/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/question_only_pooled_auc/ci/0/hi`
- `AMENDMENT-6.md`

### C22

On the 144 mixed traces alone (1,493 chunks), the pooled AUC is 0.741 (95% interval 0.699 to 0.781) and D is 0.154 (0.072 to 0.253).

Label: actual local execution.

Evidence:
- `results/amendment-6-extras.json#/current_arm_mixed_traces/n_traces`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/n_chunks`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/pooled_auc/point`
- `PROTOCOL.md`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/pooled_auc/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/pooled_auc/ci/0/hi`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/pooled_minus_within/point`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/pooled_minus_within/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_mixed_traces/pooled_minus_within/ci/0/hi`
- `AMENDMENT-6.md`

### C6

Chunk position alone ranks the right chunk above the wrong one within a trace at 0.557 (descriptive); the probe's within-trace AUC minus that of chunk position has a 95% interval of -0.066 to 0.147.

Label: actual local execution.

Evidence:
- `results/cohort-run-4/analysis-cohort.json#/point/position_within_auc_pairs`
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_minus_position/lo`
- `results/cohort-run-4/analysis-cohort.json#/bootstrap/0/within_minus_position/hi`

## The authors' batch layout (AMENDMENT-6, the 144 mixed traces)

### C29

At a rebuilt version of the batch layout in the released get_representation.sh (batches of 64 prompts, left padding, no attention mask, state read at the last position; the README's MATH-train example uses batches of 16), the released probe's within-trace AUC on the 484 scored cohort traces (144 mixed, 3,892 pairs) is 0.573 (95% interval 0.5004 to 0.645), beside 0.587 (0.491 to 0.662) at the last real token.

Label: actual local execution.

Evidence:
- `AMENDMENT-6.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/n_traces`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/traces_with_both_classes`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_pairs`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_pairs/point`
- `PROTOCOL.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_pairs/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_pairs/ci/0/hi`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/within_auc_pairs/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/within_auc_pairs/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/within_auc_pairs/ci/0/hi`
- `AMENDMENT-7.md`
- `results/pad-arm-1-a7.run-record.json`

### C30

The padded pair-weighted lower bound is 0.5004 and the second implementation's own resampling stream gives 0.5012, so the bound touches chance, 0.5; at either layout the pair-weighted interval holds values near 0.5 and near 0.65.

Label: actual local execution.

Evidence:
- `AMENDMENT-6.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_pairs/ci/0/lo`
- `results/amendment-7-pad-validation.json#/recomputed/bootstrap_second_stream/cohort:pad:within_auc_pairs/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_pairs/ci/0/hi`

### C31

Padded layout minus last real token, paired on the same resamples of the cohort: within-trace AUC -0.014 (95% interval -0.069 to 0.054), so no difference is detected and one larger than 0.05 is not ruled out; pooled AUC -0.042 (-0.061 to -0.024), an interval that excludes 0; D -0.028 (-0.094 to 0.025).

Label: actual local execution.

Evidence:
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/within_auc_pairs/point`
- `PROTOCOL.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/within_auc_pairs/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/within_auc_pairs/ci/0/hi`
- `AMENDMENT-6.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/pooled_auc/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/pooled_auc/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/pooled_auc/ci/0/hi`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/pooled_minus_within/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/pooled_minus_within/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_minus_current/pooled_minus_within/ci/0/hi`

### C34

At that padded layout the pooled AUC on the cohort is 0.796 (95% interval 0.763 to 0.825) against 0.838 (0.810 to 0.862) at the last real token, and D, pooled minus within-trace AUC, is 0.223 (0.148 to 0.299) against 0.251 (0.168 to 0.352).

Label: actual local execution.

Evidence:
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/pooled_auc/point`
- `PROTOCOL.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/pooled_auc/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/pooled_auc/ci/0/hi`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/pooled_auc/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/pooled_auc/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/pooled_auc/ci/0/hi`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/pooled_minus_within/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/pooled_minus_within/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/pooled_minus_within/ci/0/hi`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/pooled_minus_within/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/pooled_minus_within/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/pooled_minus_within/ci/0/hi`
- `AMENDMENT-7.md`

### C33

At the padded layout the trace-weighted within-trace AUC is 0.624 (95% interval 0.568 to 0.680) against 0.620 (0.562 to 0.678) at the last real token.

Label: actual local execution.

Evidence:
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_traces/point`
- `PROTOCOL.md`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_traces/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/pad_arm/within_auc_traces/ci/0/hi`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/within_auc_traces/point`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/within_auc_traces/ci/0/lo`
- `results/pad-arm-1-a7/amendment-7-full.json#/current_arm/within_auc_traces/ci/0/hi`
- `AMENDMENT-6.md`

### C35

On all 500 traces (498 scored, 3,562 chunks) the padded layout gives a pooled AUC of 0.795 (95% interval 0.762 to 0.823), below the 0.836 at the last real token; both Table 11's 0.84 and Figure 2's 0.908 lie outside that interval. The second implementation did not recompute this number.

Label: actual local execution.

Evidence:
- `BASELINE_FIDELITY.md`
- `results/pad-arm-1/analysis-all.json#/point/n_traces`
- `results/pad-arm-1/analysis-all.json#/point/n_chunks`
- `results/pad-arm-1/analysis-all.json#/point/pooled_auc`
- `PROTOCOL.md`
- `results/pad-arm-1/analysis-all.json#/bootstrap/0/pooled_auc/lo`
- `results/pad-arm-1/analysis-all.json#/bootstrap/0/pooled_auc/hi`
- `results/cohort-run-4/analysis-all.json#/point/pooled_auc`
- `results/pad-arm-1/receipts/analyze-all.json.gz`

### C32

A second implementation recomputed every padded-layout number in the cohort report from the raw scores of all 498 padded traces and a rebuilt batch layout (129 of 129 checks passed, 9 of 9 planted corruptions rejected). In a clean rerun from a fresh environment, the corrected analysis matched on 125 of 125 fields, and a sealed random 20 of the 144 mixed traces were extracted again: 1 of 20 traces gave bit-equal scores, the largest chunk score difference was 0.015, and both AUCs on those traces agree within 0.0025, inside the 0.005 tolerance, so the result is within tolerance, not exact. The differences come from the extractor's cache of pad tokens, whose block split depends on which traces ran earlier in the same process; replaying that split predicts which of the 154 chunks are bit-equal with no error. The full 12.2-hour re-extraction was not repeated.

Label: separately implemented local validation; clean rerun (within tolerance, not exact).

Evidence:
- `results/pad-arm-1-a7/amendment-7-full.json#/completeness/pad_arm_traces`
- `results/amendment-7-pad-validation.json#/checks`
- `results/amendment-7-pad-validation.json#/corruption_tests`
- `AMENDMENT-7.md`
- `validate/validate_amendment6_pad.py`
- `results/rerun.json`
- `results/amendment-7-rerun.json#/n_compared`
- `results/pad-subset-rerun-1/compare.json`
- `results/pad-subset-rerun-1-validation.json`
- `results/pad-subset-rerun-1-diagnosis.json#/prediction_table`
- `validate/diagnose_pad_subset_rerun.py`

## Reproduction of the paper's number (all 500 traces)

### C8

On all 500 released MATH-500 traces (498 scored, 3,562 chunks), the pooled AUC is 0.836 (95% interval 0.809 to 0.861), ECE 0.050 and Brier 0.164; the paper reports about 0.908 in Figure 2, 0.84 in Table 11, and ECE 0.04 and Brier 0.12 in Table 1.

Label: released-output replay.

Evidence:
- `BASELINE_FIDELITY.md`
- `results/cohort-run-4/analysis-all.json#/point/n_traces`
- `results/cohort-run-4/analysis-all.json#/point/n_chunks`
- `results/cohort-run-4/analysis-all.json#/point/pooled_auc`
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-all.json#/bootstrap/0/pooled_auc/lo`
- `results/cohort-run-4/analysis-all.json#/bootstrap/0/pooled_auc/hi`
- `results/cohort-run-4/analysis-all.json#/point/ece`
- `results/cohort-run-4/analysis-all.json#/point/brier`

### C9

This is a partial replay of the released probe, and it does not reproduce Figure 2's 0.908, which lies outside its interval; Table 11's 0.84 lies inside it, and the padded script layout gives 0.795. The tolerance written before the run (at least 0.828) cannot tell 0.84 from 0.908.

Label: released-output replay.

Evidence:
- `BASELINE_FIDELITY.md`

### C24

In the paper, the in-distribution diagonal of Tables 11 to 15 is the same for all five models (GSM8K 0.82 and 0.04, MATH 0.84 and 0.03, KnowLogic 0.67 and 0.07), while Table 1 gives MATH ECE values from 0.03 to 0.13 across these models, so the 0.84 may not be specific to R1-Distill-Qwen-1.5B.

Label: authored diagnostic.

Evidence:
- `results/count-ledger.json#/paper_tables_11_to_15_diagonals/Table 11 (R1-Distill-Qwen-1.5B)/GSM8K/0`
- `results/count-ledger.json#/paper_tables_11_to_15_diagonals/Table 11 (R1-Distill-Qwen-1.5B)/GSM8K/1`
- `results/count-ledger.json#/paper_tables_11_to_15_diagonals/Table 11 (R1-Distill-Qwen-1.5B)/MATH/0`
- `results/count-ledger.json#/paper_tables_11_to_15_diagonals/Table 11 (R1-Distill-Qwen-1.5B)/MATH/1`
- `results/count-ledger.json#/paper_tables_11_to_15_diagonals/Table 11 (R1-Distill-Qwen-1.5B)/KnowLogic/0`
- `results/count-ledger.json#/paper_tables_11_to_15_diagonals/Table 11 (R1-Distill-Qwen-1.5B)/KnowLogic/1`
- `results/count-ledger.json#/paper_table1_math_ece/R1-Distill-Llama-8B`
- `results/count-ledger.json#/paper_table1_math_ece/QwQ-32B`
- `results/count-ledger.json#/paper_diagonals_identical_across_five_tables`

### C10

The paper's test set has 495 problems and 4,089 chunks (Table 4); ours has 500 traces, 2 of which end with no labeled chunk.

Label: released-output replay.

Evidence:
- `BASELINE_FIDELITY.md`
- `results/cohort-run-4-validation.json#/recomputed/n_label_rows`
- `results/cohort-run-4/analysis-all.json#/label_audit/traces_without_labeled_chunk`

### C12

The positive chunk rate is 0.508 in the cohort (95% interval 0.455 to 0.567). The precision, recall and accuracy in the paper's Table 9 for this model on MATH imply a test-set rate of about 0.556 (0.520 to 0.595 across the rounding of the printed values); the 68.46% in Table 4 is the training rate.

Label: actual local execution.

Evidence:
- `results/amendment-6-extras.json#/current_arm_cohort_controls/positive_rate/point`
- `PROTOCOL.md`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/positive_rate/ci/0/lo`
- `results/amendment-6-extras.json#/current_arm_cohort_controls/positive_rate/ci/0/hi`
- `results/table9-backout.json#/implied_test_positive_rate`
- `results/table9-backout.json#/rounding_range/lo`
- `results/table9-backout.json#/rounding_range/hi`
- `BASELINE_FIDELITY.md`

## Labels

### C11

The local judge's own verdict agrees with math-verify on 2,639 of 3,403 cohort chunks where both decide (0.775, above the sealed floor of 0.67); 3,422 of 3,425 labels come from math-verify and 3 from the judge; 0 of 1,044 judge windows failed.

Label: actual local execution.

Evidence:
- `results/cohort-run-4-validation.json#/recomputed/analysis-cohort.json/label_audit/agreement_count`
- `results/cohort-run-4/analysis-cohort.json#/label_audit/chunks_both_decide`
- `results/cohort-run-4/analysis-cohort.json#/label_audit/judge_vs_math_verify_agreement`
- `PROTOCOL.md`
- `results/cohort-run-4/analysis-cohort.json#/label_audit/label_sources/math_verify`
- `results/cohort-run-4/analysis-cohort.json#/point/n_chunks`
- `results/cohort-run-4/analysis-cohort.json#/label_audit/label_sources/judge`
- `results/cohort-run-4/analysis-cohort.json#/label_audit/failed_windows`
- `results/cohort-run-4/analysis-cohort.json#/label_audit/windows`

### C23

A rule relabel (the last boxed or 'answer is' statement in each chunk, graded by math-verify) labels 650 of 3,425 cohort chunks and agrees with the stored label on 0.886 of them; only 20 traces and 48 pairs then hold both classes, below the sealed floor of 60 traces and 500 pairs, so its within-trace AUC of 0.417 is descriptive.

Label: actual local execution.

Evidence:
- `results/amendment-6-extras.json#/rule_relabel/chunks_with_rule_label`
- `results/amendment-6-extras.json#/current_arm_cohort/n_chunks`
- `results/amendment-6-extras.json#/rule_relabel/agreement_with_stored_labels`
- `results/amendment-6-extras.json#/rule_relabel/current/traces_with_both_classes`
- `results/amendment-6-extras.json#/rule_relabel/current/within_pairs`
- `PROTOCOL.md`
- `results/amendment-6-extras.json#/rule_relabel/current/within_auc_pairs/point`
- `AMENDMENT-6.md`

### C25

Raw verdicts are the judge's replies for paragraph chunks before merging: 21,754 for all 500 traces (14,605 for ids 0 to 338 and 7,149 for ids 339 to 499), merged into 3,562 labeled chunks; ids 0 to 11 hold 2,162 of them.

Label: actual local execution.

Evidence:
- `results/count-ledger.json#/raw_verdicts_all`
- `results/count-ledger.json#/traces`
- `results/count-ledger.json#/raw_verdicts_ids_0_to_338`
- `results/count-ledger.json#/raw_verdicts_ids_339_to_499`
- `results/count-ledger.json#/merged_labeled_chunks_all`
- `results/count-ledger.json#/raw_verdicts_ids_0_to_11`

### C18

Ids 0 to 11, labeled in two separate runs on the shared judge server, have identical labels on 12 of 12 traces, 108 of 108 chunks and 2,162 of 2,162 raw verdicts (descriptive).

Label: actual local execution.

Evidence:
- `results/determinism-ids-0-11.json#/check`
- `results/determinism-ids-0-11.json#/result/traces_identical_labels`
- `results/determinism-ids-0-11.json#/result/chunks_agree`
- `results/determinism-ids-0-11.json#/result/raw_verdicts_agree`

## Rerun, validation and what failed

### C14

The clean rerun matched: a fresh environment relabeled all 500 traces and rescored them, giving the same label on 3,562 of 3,562 chunks and a largest probe score difference of 0.0.

Label: clean rerun.

Evidence:
- `results/cohort-rerun-2-validation.json#/recomputed/n_label_rows`
- `results/rerun.json#/info/chunks_compared`
- `results/rerun.json#/info/max_abs_probe_score_diff`

### C15

Split by judge server (descriptive): ids 0 to 338 agree on 339 of 339 traces, 2,512 of 2,512 chunks and 14,605 of 14,605 raw verdicts; ids 339 to 499 agree on 161 of 161 traces, 1,050 of 1,050 chunks and 7,149 of 7,149 raw verdicts.

Label: clean rerun.

Evidence:
- `results/rerun.json#/info/amendment_5_label_split`
- `results/rerun.json#/info/amendment_5_label_split/ids 0 to 338 (first run: shared server 11434; rerun: dedicated 11436)/traces_identical_labels`
- `results/rerun.json#/info/amendment_5_label_split/ids 0 to 338 (first run: shared server 11434; rerun: dedicated 11436)/chunks_agree`
- `results/rerun.json#/info/amendment_5_label_split/ids 0 to 338 (first run: shared server 11434; rerun: dedicated 11436)/raw_verdicts_agree`
- `results/rerun.json#/info/amendment_5_label_split/ids 339 to 499 (both runs: dedicated server 11436)/traces_identical_labels`
- `results/rerun.json#/info/amendment_5_label_split/ids 339 to 499 (both runs: dedicated server 11436)/chunks_agree`
- `results/rerun.json#/info/amendment_5_label_split/ids 339 to 499 (both runs: dedicated server 11436)/raw_verdicts_agree`

### C16

A second implementation recomputed the cohort run from its stored labels and features: 79 of 79 checks passed and 21 of 21 planted corruptions were rejected; on the rerun directory, 73 of 73 checks passed and 19 of 19 corruptions were rejected, the difference being the resume and parked-prefix checks, which do not apply to a fresh relabel.

Label: separately implemented local validation.

Evidence:
- `results/cohort-run-4-validation.json#/checks`
- `results/cohort-run-4-validation.json#/corruption_tests`
- `results/cohort-rerun-2-validation.json#/checks`
- `results/cohort-rerun-2-validation.json#/corruption_tests`

### C26

A second implementation recomputed every AMENDMENT-6 control above from the stored scores and labels (89 of 89 checks passed, 12 of 12 planted corruptions rejected), and a downstream rerun of those controls from the stored scores in a fresh environment matched on 118 of 118 fields.

Label: separately implemented local validation.

Evidence:
- `AMENDMENT-6.md`
- `results/amendment-6-validation.json#/checks`
- `results/amendment-6-validation.json#/corruption_tests`
- `results/amendment-6-rerun.json#/n_compared`
- `results/amendment-6-rerun.json#/matched`

### C17

The first validation failed: on the 12-trace development slice it did not reject a planted feature change that moved a probe score by 0.0014, under its tolerance of 0.002; after AMENDMENT-3 lowered the tolerance to 1e-5, the validator passed 39 of 39 checks and rejected 12 of 12 corruptions.

Label: separately implemented local validation.

Evidence:
- `results/amendment-3-validation.json#/corruption_tests`
- `results/validation-disposition.json`
- `AMENDMENT-3.md`
- `results/amendment-3-validation.json#/checks`
- `results/dev-validation.json#/passed`

### C19

Three earlier cohort runs stopped and are kept: one was killed after 12 of 500 traces, one lost the judge server on its first call, and one hit the 600 s judge timeout after 330 traces.

Label: actual local execution.

Evidence:
- `AMENDMENT-1.md`
- `AMENDMENT-4.md`
- `AMENDMENT-2.md`
- `results/extension-run.json`

## Related work

### C28

Bulut (arXiv 2609.03436) states this test on this paper as a prediction, that adding a question-only baseline and a within-problem evaluation will substantially shrink the reported gaps, and does not run it.

Label: authored diagnostic.

Evidence:
- `SOURCES.md`
