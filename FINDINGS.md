# Findings

Study: does the released correctness probe of Zhang, Chen, Pan, Zhao, Panda, Li and He, "Reasoning Models Know When They're Right: Probing Hidden States for Self-Verification" (COLM 2025, arXiv 2504.05419), rank right chunks above wrong chunks inside one reasoning trace? Model DeepSeek-R1-Distill-Qwen-1.5B, released MATH-train probe, released MATH-500 traces. Every number below is read from a results file. CLAIMS.md and claims.json give the file and JSON pointer for each, and `validate/check_claims.py` re-reads them (59 claims, 443 checks, 0 problems).

## Primary result

Label: actual local execution, under a locally hash-sealed protocol (PROTOCOL.md, sealed 9 Dec 2026, with AMENDMENT-1 to AMENDMENT-12). AMENDMENT-8 to AMENDMENT-12 were each sealed before their run. Some control intervals and the AMENDMENT-6 reading rules were sealed after their point values were known, the fix round 2 paired intervals (results/paired-intervals-r2.json) had no sealed rule, and the ruling 1 diagnostics (C55 to C58) were chosen after earlier results were seen; each is marked where it appears.

Evaluation cohort: 486 traces (all 500 less a 12-trace development slice and 2 traces read in smoke tests), 484 scored, because 2 traces end with no labeled chunk. Under the sealed judge: 3,425 labeled chunks, 144 traces with both a right and a wrong chunk ("mixed"), 3,892 same-trace right-wrong pairs. Under the second judge (AMENDMENT-9): 4,754 chunks, 217 mixed traces, 7,090 pairs. Chance is 0.5 for every AUC.

### Lead: the range across judges (AMENDMENT-11)

AMENDMENT-11 scored the five AMENDMENT-10 probes (retrained with the authors' training recipe on local labels and last-real-token features, seeds 0 to 4) on both judges' stored labels and features. Over the ten probe and judge cells, with 95% problem-cluster intervals (10,000 resamples, stream 0):

| Statistic | Range of the ten point values | Lowest lower bound to highest upper bound | Mean, sealed judge | Mean, second judge | Released probe, sealed and second judge |
|---|---|---|---|---|---|
| Pooled AUC | 0.857 to 0.867 | 0.828 to 0.891 | 0.861 | 0.864 | 0.838, 0.837 |
| Within-trace AUC, each pair weighted equally | 0.563 to 0.672 | 0.507 to 0.736 | 0.578 | 0.660 | 0.587, 0.679 |
| Within-trace AUC, each mixed trace weighted equally | 0.620 to 0.721 | 0.565 to 0.760 | 0.625 | 0.696 | 0.620, 0.683 |
| D, pooled minus pair-weighted within-trace | 0.194 to 0.300 | 0.136 to 0.356 | 0.283 | 0.204 | 0.251, 0.158 |

By AMENDMENT-11's sealed reading rule, both within-trace weightings are above 0.5 for every retrained probe under both judges (lowest lower bounds 0.507 pair-weighted, 0.565 trace-weighted), and all ten D intervals exclude 0 (lowest lower bound 0.136). So for the retrained probes the within-trace AUC sits above chance and far below the pooled AUC under either judge; how far below depends on the judge. Second judge minus sealed judge, paired for each retrained probe: no seed's pooled interval excludes 0; the pair-weighted within-trace interval excludes 0 for 4 of 5 seeds (seed 0: 0.062, -0.005 to 0.137), the trace-weighted one for 3 of 5, and D for 4 of 5. The judge-1 points equal AMENDMENT-10's exactly. The two judges share the window prompt, the merge rule and math-verify, so the second judge is not an independent labeling, and neither judge is checked against human or Gemini labels.

### The comparison the judge moves least: a trained question-only probe (AMENDMENT-12)

Pooled AUC is the quantity the judge moves least, so AMENDMENT-12 asks how much of it a probe can reach from the question alone. A question-only probe was trained on the stored end-of-question hidden state with the same recipe, rows, labels, class weights, 798 and 200 trace split and seeds 0 to 4 as the chunk probe, and differs only in its input. On the 3,425 cohort chunks under the sealed judge:

- Chunk probe 0.861 against question-only probe 0.828 (per seed 0.825 to 0.829). Chunk minus question-only, seed mean: 0.033 (95% paired interval 0.008 to 0.061). Every seed gives the same side (0.032 to 0.035, lower bounds 0.004 to 0.011).
- Sealed reading (margin 0.02): the chunk probe is higher, but the difference is neither equivalent within the margin nor larger than it, because the lower bound of 0.008 lies between 0 and 0.02.
- Second judge, reported beside the primary and not changing its reading: 0.064 (0.039 to 0.092); there the lower bound exceeds 0.02.

So the hidden state at the end of the question, before any reasoning token, reaches a pooled AUC of 0.828, about 96% of the chunk probe's 0.861 under the sealed judge (a ratio of point values, descriptive). Five seeds of one recipe are five values, not a noise estimate, and the difference between two separately trained probes is not read causally.

### The sealed primary (released probe) beside the retrained probes and the second judge

| Measure (chance 0.5 for every AUC) | Released probe, sealed judge (sealed primary) | Five retrained probes, sealed judge (AMENDMENT-10) | Released probe, second judge (AMENDMENT-9) |
|---|---|---|---|
| Pooled AUC | 0.838 (0.810 to 0.862) | mean 0.861, seed range 0.857 to 0.863 | 0.837 (0.808 to 0.862) |
| Within-trace AUC, each pair weighted equally | 0.587 (0.491 to 0.662) | mean 0.578, seed range 0.563 to 0.590; lower bounds 0.507 to 0.520 | 0.679 (0.626 to 0.729) |
| Within-trace AUC, each mixed trace weighted equally | 0.620 (0.562 to 0.678) | mean 0.625, seed range 0.620 to 0.634; lower bounds 0.564 to 0.576 | 0.683 (0.644 to 0.722) |
| Pooled minus pair-weighted within-trace (D) | 0.251 (0.168 to 0.352) | mean 0.283, seed range 0.271 to 0.300; lower bounds 0.202 to 0.240 | 0.158 (0.103 to 0.216) |
| Mixed traces, within-trace pairs | 144, 3,892 | 144, 3,892 | 217, 7,090 |

Intervals are 95% percentile intervals from 10,000 problem-cluster resamples (stream 0), with each resampled copy of a trace given its own id so copies never pair.

Outcome rules were applied in their sealed order. The label audit passed (agreement 0.775, floor 0.67), but it is a weak gate: math-verify supplies 3,422 of the 3,425 final labels, and the audit does not test segmentation (see Labels). The power floor passed (144 mixed traces against at least 60; 3,892 pairs against at least 500). Rule b then holds: the pair-weighted within-trace interval includes 0.5 and the D lower bound is above 0.10. The protocol's category name for rule b is not used, because one sampled trace per problem cannot separate problem difficulty from other differences between traces; what the pooled AUC holds beyond within-trace ranking is called between-trace (trace-constant) signal here. Resampling streams 1 and 2 give the same outcome (D lower bounds 0.171 and 0.170, every bound within 0.004 of stream 0, inside the sealed 0.01).

H1, as sealed, needed the released probe's pair-weighted within-trace lower bound above 0.5; that bound is 0.491, so H1 is not met and the pair-weighted result for the released probe is inconclusive about chance. Its trace-weighted interval (0.562 to 0.678) excludes 0.5. Across the seven settings in this table, the trace-weighted lower bound is above 0.5 every time and the pair-weighted one in six of seven; they share traces and features, and six share labels, so they are not seven replications.

Retraining (AMENDMENT-10). The sealed reading rule asks whether all five seeds' within-trace intervals fall on the same side of 0.5 as the released probe's. Trace-weighted: every lower bound is above 0.5 (0.564 to 0.576, released 0.562), so the rule calls it stable to retraining. Pair-weighted: the retrained lower bounds are 0.507 to 0.520 and the released one is 0.491, so the rule calls it not stable. That is a change in which side of 0.5 a lower bound falls on, not a detected change in performance: each seed minus the released probe has within-trace intervals that include 0 for both weightings (its pooled intervals exclude 0, lower bounds 0.006 to 0.012). The retrained probes use local labels and last-real-token features and the released probe does not, so no difference between them is read causally.

Pairs and pooled AUC. Within-trace pairs are 3,892 of 2,931,900 right-versus-wrong pairs (0.13%), so the pooled AUC is almost entirely a comparison across traces. With that share, a large D is close to guaranteed whenever the trace-level signal is strong, and D restates the two AUCs rather than adding a third result. That is why the lead is the within-trace range across judges and the question-only probe comparison, not D.

Trace-mean control. Giving every chunk its trace's mean probe score removes all within-trace ranking (its within-trace AUC is 0.5 by definition) and uses later chunks, so it is not a usable early-exit rule. It gives a pooled AUC of 0.860 (0.828 to 0.887), above the probe's own chunk scores by 0.022 (paired 0.011 to 0.033). On the paper's metric a score with no within-trace ranking scores higher than the chunk scores. Averaging can remove noise from a trace-level signal, so this does not show that the chunk scores lack within-trace information.

The bar item of more seeds than the paper is met by AMENDMENT-10 and AMENDMENT-12: five fresh probe trainings each, seeds 0 to 4. The three resampling streams are bootstrap streams over the same data, not model seeds, and the judge runs at temperature 0 with seed 0.

## Controls beside it

Same chunks, labels and features as the probe, cohort run, sealed judge. Intervals marked AMENDMENT-6 come from that amendment, written and hash-sealed before they were computed. A second implementation recomputed every one of them (89 of 89 checks, 12 of 12 planted corruptions rejected), and a downstream rerun from the stored scores in a fresh environment matched on 118 of 118 fields.

- Trained question-only probe (AMENDMENT-12): reported in the primary result above (0.828 against 0.861, difference 0.033, 0.008 to 0.061).
- Released probe read at the end of the question (AMENDMENT-6): pooled AUC 0.809 (0.770 to 0.842). Question-only minus probe, paired on the same resamples: -0.029 (-0.064 to 0.003), so the released probe's chunk scores are not shown to beat the same probe read before any reasoning. This interval was computed in fix round 2 after the point values were known, with no sealed rule (results/paired-intervals-r2.json; second implementation 62 of 62 checks, 7 of 7 planted corruptions rejected). The near miss is in the probe's favour.
- Retrained probes read at the end of the question (ruling 1, R1-c, post hoc): chunk minus question-only pooled AUC is 0.083 to 0.206 across the five seeds, and every seed's paired interval lies above 0 (lowest lower bound 0.044). Their question-only readings move far more across seeds (0.657 to 0.779) than their chunk scores (0.857 to 0.863). A chunk-trained probe read at the question is off its training input, which is why AMENDMENT-12 trained a question-only probe.
- Mixed traces only (AMENDMENT-6): on the 144 traces with both classes (1,493 chunks), the pooled AUC is 0.741 (0.699 to 0.781) and D is 0.154 (0.072 to 0.253). The gap between pooled and within-trace AUC is still there inside the traces that hold all the within-trace evidence.
- Chunk position, the label-free within-trace rule: within-trace AUC 0.557, descriptive. The probe minus position difference has a 95% interval of -0.066 to 0.147. It includes 0, so the probe is not shown to rank chunks inside a trace better than their order does.

## Judge sensitivity: a second judge family (AMENDMENT-9)

Label: actual local execution; recomputed by a separately implemented local validation; downstream rerun of the analysis from stored labels and features, exact.

The judge decides which raw chunks reach a result, so it sets the merge points, which traces are mixed and every within-trace pair. AMENDMENT-9 relabeled the 486 cohort traces with a judge from another model family, gemma2 9B instruct at 4-bit (digest c20bec88...), on the shared server with `num_ctx` 8,192, and kept everything else sealed: chunking, the window prompt, math-verify deciding correctness, the merge rule, the last-real-token features and the released probe. 1 of 1,044 second-judge windows failed, below the 5% caveat line. No prompt reached the 8,192-token context (the largest was 5,071 tokens); 5 of 1,044 replies stopped at the output-length cap.

Only 101 of the 144 traces mixed under the sealed judge stay mixed under the second judge. 43 stop being mixed, and 116 traces become mixed only under the second judge, for 217 in all. The second judge splits the cohort into 4,754 merged chunks (9.78 per trace over the 486 cohort traces) against 3,425 under the sealed judge (7.05 per trace over the same 486; 7.08 over the 484 scored traces) and 8.26 per problem in the paper (Table 4). Where both judges mark a raw chunk as reaching a result (2,129 chunks) they agree on its label for 0.866 of them; 1,296 chunks reach a result only under the sealed judge and 2,625 only under the second, so the judges share 2,129 of the 6,050 chunks that either marks (35%), and this disagreement is in no interval reported here. Neither judge is a gold standard: the disagreement shows how far the segmentation can move, not which judge is right.

Released probe, same features, each judge's labels (stream 0; streams 1 and 2 agree within 0.003 on every bound):

| Measure | Sealed judge | Second judge | Second minus sealed, paired |
|---|---|---|---|
| Pooled AUC | 0.838 (0.811 to 0.862) | 0.837 (0.808 to 0.862) | interval -0.022 to 0.019 |
| Within-trace AUC, pair-weighted | 0.587 (0.491 to 0.663) | 0.679 (0.626 to 0.729) | interval 0.015 to 0.186 |
| Within-trace AUC, trace-weighted | 0.620 (0.563 to 0.676) | 0.683 (0.644 to 0.722) | interval 0.004 to 0.123 |
| D, pooled minus pair-weighted within | 0.251 (0.168 to 0.353) | 0.158 (0.103 to 0.216) | interval -0.185 to -0.019 |

The sealed-judge intervals in this table come from the AMENDMENT-9 resamples, whose unit is the union of cohort ids labeled by either judge (486 traces), so they differ in the third decimal from the primary table's.

- Both within-trace lower bounds under the second judge are above 0.5. Because the two judges share the window prompt, the merge rule and math-verify, this does not show the within-trace signal is free of the labeling pipeline; it shows it is not specific to one judge model's merge points.
- Its size depends on the judge. Both paired within-trace differences exclude 0, and D shrinks from 0.251 to 0.158, still above 0.10. No change in pooled AUC is detected; the paired interval of -0.022 to 0.019 still allows a change of about 2 points either way. Of the three checks run on the within-trace AUC (second judge, padded layout, retrained probes), the judge is the only one whose paired differences exclude 0.
- On the 144 sealed-judge mixed traces alone (stream 0, a subset chosen by the sealed judge): pair-weighted within-trace AUC 0.660 (0.598 to 0.724) under the second judge against 0.587 (0.493 to 0.662), trace-weighted 0.651 (0.598 to 0.704) against 0.620 (0.562 to 0.678). Only 101 of these 144 hold both classes under the second judge.
- Two readings fit and no run here separates them: the sealed judge's coarser segmentation merges right and wrong steps and pulls its within-trace AUC toward 0.5, or the second judge's finer segmentation creates easier pairs.

How the run record was written: the launcher's chain shell for this arm was stopped at 13:25 IST on 12 Dec while its score subshell kept running. A relaunch of the same chain, queued at 17:48, was refused with exit 2 at 20:51 because the label phase had already exited 0, and that launcher wrote a run record with exit code 2. That record does not describe the arm; it is kept aside unedited as results/a9-judge2-1.run-record.relaunch-rc2-orchestrator.json. The score phase finished at 22:20 (inferred from its receipt), the analysis was then run outside the launcher, and results/a9-judge2-1.run-record.json (exit 0, three receipts) was written after it.

## Early-exit replay (AMENDMENT-8) against rules that cannot rank chunks inside a trace

Label: actual local execution; recomputed by a separately implemented local validation; downstream rerun from the stored scores, exact.

The paper motivates the probe with early exit (Figure 5, on R1-Distill-Llama-8B): stop at the first chunk whose probe score exceeds a threshold; at 0.85 it reports about 24% fewer generated tokens at roughly the no-exit accuracy. AMENDMENT-8 replays that rule on the stored scores of the 484 scored cohort traces and compares it, at the same token saving on the same resampled traces, with rules that use no within-trace order. Savings in AMENDMENT-8 are measured to the last labeled chunk.

At threshold 0.85, last real token:

- The probe rule saves 0.152 (0.124 to 0.185) of the tokens at accuracy 0.715 (0.674 to 0.754). With no exit the accuracy is 0.727; probe minus no exit is -0.012 (-0.037 to 0.010).
- E8-1, primary: probe minus a rule fed only the question-time score, at the same saving, -0.002 (-0.025 to 0.020).
- E8-2: probe minus the static rule (stop after a fixed number of chunks, the paper's comparator), -0.001 (-0.029 to 0.025).
- E8-3: probe minus the trace-mean rule (uses later chunks, not usable), 0.008 (-0.014 to 0.031).

All three read "no detected difference". None is equivalent within the sealed 0.02 margin: E8-1 and E8-2 have lower bounds below -0.02, and E8-3's upper bound is above 0.02. The same reading holds at thresholds 0.8 and 0.9 and at the padded layout, where 0.85 saves only 0.097 (0.068 to 0.133). Streams 1 and 2 agree within 0.01 on every bound. The intervals are about 2 accuracy points wide on each side, so the replay neither shows the rules are equal nor detects a probe advantage.

The blind rules are read along their whole knob path at the probe's saving, with linear interpolation between adjacent settings, which favours them slightly over a single preset knob; the probe rule gets one fixed threshold. By definition, accuracy differences between rules come only from the 144 mixed traces, because in any other trace every stopping chunk has the same label. At 0.85, 277 traces stop before their last chunk and 75 of them are mixed; in those 75 the stopping chunk is right in 47 and the last chunk in 53 (descriptive).

Why no-exit accuracy is 0.727 when 411 of 500 traces end correct (ruling 1, R1-a, post hoc). The replay scores a trace by its last labeled chunk, which is right in 352 of 484 scored cohort traces (0.727). The released final-answer field is right in 396 of the same 484 (0.818), 398 of the 486 cohort traces and 411 of all 500. The two disagree on 62 traces: 53 end on a wrong labeled chunk with a right final answer (24 of them mixed), and 9 end on a right chunk with a wrong final answer (3 mixed). The gap is therefore a label-source difference: text after the last labeled chunk, or a final answer the judge did not mark as a result.

To the end of generation (ruling 1, R1-d, post hoc). 12.2% of generated tokens fall after the last labeled chunk. Taking cost to the end of the released completion, the probe rule at 0.85 saves 0.201 (0.166 to 0.241) of the tokens (0.230 at 0.8, 0.148 at 0.9), at accuracy 0.733 against 0.818 with no exit, a difference of -0.085 (-0.114 to -0.058). Stopped traces are scored by their chunk label and unstopped ones by the released final answer, so part of that drop comes from mixing the two label sources (the same-source comparison above gives -0.012, -0.037 to 0.010). The paper's about 24% at roughly no loss is on R1-Distill-Llama-8B with its own probe; this is R1-Distill-Qwen-1.5B with local labels and the released Qwen probe, so the two are a difference in setup and say nothing about the paper's Llama-8B result. The second implementation rebuilt the whole-generation token total as the last-chunk count plus the separately tokenized completion suffix and got 2,711,318 against 2,720,016 tokens (0.32% low); it compares token totals within 0.5% and savings within 0.005, a tolerance set after a scratch run showed the 0.32%.

## A rebuilt batch layout of the released get_representation.sh (AMENDMENT-6 and AMENDMENT-7)

Label: actual local execution; recomputed by a separately implemented local validation; clean rerun within tolerance, not exact.

AMENDMENT-6, written and hash-sealed before any feature of this arm was computed on a cohort trace, rebuilds one reading of the feature layout in the released `get_representation.sh` (whether it is the layout behind the released probe is not established; see Limits): batches of 64 prompts in the released script's order, left padding (this tokenizer's default), no attention mask, state read at the last position, scored with the released probe on the stored labels. No label was remade and no judge was called. Extraction covered all 498 scored traces in two steps (27,840.8 s for the 144 mixed traces, 16,250.5 s for the other 354, about 12.2 hours in total). In the cohort, 59 of 3,425 chunks have no pad and the median pad is 11,874 tokens.

The last step of that chain, analyze-full, exited 1 after 0.2 s on 12 Dec at 06:35 IST with "pad arm lacks 2 traces of the full set" and wrote no output. The sealed check required every one of the 486 cohort ids in the pad arm, but cohort traces 106 and 437 end with no labeled chunk and have no row in either arm, so the check could never pass. AMENDMENT-7, sealed before the corrected analysis ran, replaces that check and nothing else: the pad arm must hold exactly the 484 cohort traces that the last-real-token run scored. It then runs the sealed analysis unchanged, in a new directory (results/pad-arm-1-a7). No feature was re-extracted. The failed run is kept unedited in results/pad-arm-1.

Both feature arms on the same 484 cohort traces, 3,425 chunks, 144 mixed traces and 3,892 within-trace pairs, on the same resamples (stream 0; streams 1 and 2 agree within 0.01 on every bound):

| Measure | Padded layout | Last real token | Padded minus last real token, paired |
|---|---|---|---|
| A6-1, within-trace AUC, pair-weighted | 0.573 (0.5004 to 0.645) | 0.587 (0.491 to 0.662) | -0.014 (-0.069 to 0.054) |
| Within-trace AUC, trace-weighted | 0.624 (0.568 to 0.680) | 0.620 (0.562 to 0.678) | 0.004 (-0.053 to 0.062), fix round 2 |
| A6-2, pooled AUC | 0.796 (0.763 to 0.825) | 0.838 (0.810 to 0.862) | -0.042 (-0.061 to -0.024) |
| D, pooled minus within-trace | 0.223 (0.148 to 0.299) | 0.251 (0.168 to 0.352) | -0.028 (-0.094 to 0.025) |

Chance is 0.5 for every AUC. The trace-weighted paired interval was computed in fix round 2 on the same resamples (results/paired-intervals-r2.json), after the point values were known; streams 1 and 2 give -0.056 to 0.060 and -0.052 to 0.060.

- A6-1: reading rule 1 of AMENDMENT-6 is triggered, because the padded pair-weighted lower bound, 0.5004, is above 0.5. That trigger is fragile: the margin of 0.0004 is inside resampling noise (streams 1 and 2 give 0.5009 and 0.5017, the second implementation's own stream 0.5012, and an audit script's 2,000-resample bootstrap of the 144 mixed traces 0.49999), so it is not read as a change between layouts. At either layout the interval holds values near 0.5 and near 0.65.
- A6-3: the within-trace difference is -0.014 (-0.069 to 0.054). Under rule 3, no difference is detected and one larger than 0.05 is not ruled out.
- A6-2: the padded layout lowers the pooled AUC by 0.042 (-0.061 to -0.024), an interval that excludes 0. D stays well above 0.10 at both layouts.
- On the 144 mixed traces alone (AMENDMENT-6 mixed phase, results/pad-arm-1/amendment-6-mixed.json): pooled 0.729 (0.684 to 0.769) padded against 0.741 at the last real token; D 0.155 (0.088 to 0.228) against 0.154.
- Rule relabel at both layouts (descriptive): 20 traces and 48 pairs hold both rule-label classes, below the floor of 60 traces and 500 pairs; 0.458 padded against 0.417.

A second implementation (`validate/validate_amendment6_pad.py`, numpy and the standard library, nothing from src/ or scripts/) rebuilt the batch layout from token lengths and recomputed every point, count, pad statistic and both arms' bounds on its own resampling stream, for all 498 padded traces. It reads the scores file by phase: the first 144 lines are the mixed traces, and the first 158 lines (144 mixed plus 14 written before a laptop reboot stopped the rest phase) hash to the value recorded before the resume, so the resume only appended. 129 of 129 checks passed and 9 of 9 planted corruptions were rejected (results/amendment-7-pad-validation.json).

The rest phase was stopped by a laptop reboot at about 22:45 IST on 11 Dec after 14 of 354 traces and resumed in the same directory at 01:54 IST on 12 Dec by `scripts/resume_pad_arm_rest.sh`, which runs the sealed runner unchanged and skips traces already scored. AMENDMENT-6 covers a resume of the mixed phase only, so this resume is not an amendment; the state before it is in results/pad-arm-1.resume.json.

## Partial replay of the paper's number

Label: released-output replay (released traces and released probe, re-made labels, re-extracted features). This is a released-probe replay that approximately matches Table 11 (0.836 against 0.84); Figure 2's 0.908 is not reproduced.

On all 500 released MATH-500 traces (498 scored, 3,562 chunks), the pooled AUC is 0.836, 95% interval 0.809 to 0.861. ECE is 0.050 and Brier 0.164. The paper reports about 0.908 in Figure 2 (bar height read from the vector figure), 0.84 in its Table 11 diagonal, and ECE 0.04 and Brier 0.12 in Table 1. Figure 2's 0.908 lies outside the interval; Table 11's 0.84 lies inside it. The replay clears the tolerance written before the run (at least 0.828), but that tolerance cannot tell 0.84 from 0.908, so clearing it is not a reproduction of Figure 2. Brier depends on the base rate, which differs between the two test sets (below), so the Brier values are not directly comparable. An exact reproduction would need the authors' labels and hidden states, which are not released.

At the padded layout the pooled AUC on all 500 traces (498 scored, 3,562 chunks) is 0.795 (0.762 to 0.823), so both 0.84 and 0.908 lie outside it (results/pad-arm-1/analysis-all.json; the second implementation did not recompute this number). Rebuilding the batch layout of the released script therefore moves the pooled number further from the paper's values. Weights (bfloat16 here, 4-bit NF4 there) and labels still differ, so this is a difference in setup, not a measurement of the authors' pipeline.

Something in the paper's tables to flag to the authors: the in-distribution diagonal of Tables 11 to 15 is the same for all five models (GSM8K 0.82 and 0.04, MATH 0.84 and 0.03, KnowLogic 0.67 and 0.07), while Table 1 gives MATH ECE values from 0.03 to 0.13 across these models, and Table 11's MATH ECE of 0.03 differs from Table 1's 0.04 for this model. The 0.84 that this study matches may therefore not be specific to R1-Distill-Qwen-1.5B (transcription in results/count-ledger.json).

Counts: the paper's test set has 495 problems and 4,089 chunks (Table 4), 8.26 chunks per problem. Ours has 500 traces, 2 with no labeled chunk, so 498 scored, with 3,562 chunks, 7.15 per trace. The cohort is 486 of those traces, 484 scored, with 3,425 chunks, 7.08 per scored trace. The problem counts are close: the paper's five missing problems are consistent with judge outputs that failed to parse, which the released code drops (an inference, not a check). The chunk counts are not reconciled: about 13% fewer chunks per trace here on the all-500 basis (7.15 against 8.26), the most concrete sign that the local segmentation differs from the authors' (results/paired-intervals-r2.json `chunk_gap`).

Positive chunk rate, test against test: 0.508 in the cohort (0.455 to 0.567). The paper's Table 9 precision (0.84), recall (0.88) and accuracy (0.84) for this model on MATH imply a test-set rate of about 0.556, or 0.520 to 0.595 across the rounding of the printed values (`scripts/table9_backout.py`, results/table9-backout.json). The two ranges overlap. The 68.46% in Table 4 is the paper's training rate, so it is the wrong number to compare against.

Setup differences that can move the pooled number (none is isolated by a finished run here, so none is offered as the cause of the gap to Figure 2):

- Labels: the paper used Gemini 2.0 Flash on whole traces. Here a local judge (qwen2.5 7B instruct, 4-bit) marks which chunks reach a result, and math-verify grades them against the reference.
- Features: here, bfloat16 weights on MPS, read at each prompt's last real token, alone. The released script loads 4-bit NF4 on CUDA and runs batches of 64 (its README example uses 16) with no attention mask, reading position -1. AMENDMENT-6 found that this model's tokenizer pads on the left (class default of `LlamaTokenizerFast` in transformers 4.56.2; the released requirements pin no version), so at that layout position -1 is the prompt's own last token, preceded by pad tokens that every real token attends to. The arm that rebuilds this layout is reported above: it lowers the pooled AUC and leaves both within-trace AUCs within 0.014 of this study's, with no difference detected.

## Labels

Label: actual local execution.

Under the sealed judge, its own verdict agrees with math-verify on 2,639 of 3,403 cohort chunks where both decide (0.775, above the sealed 0.67 floor). The final correctness label comes from math-verify for 3,422 of 3,425 chunks and from the judge for 3. So the judge mostly decides segmentation (which chunk states a result), not correctness, and the audit agreement says little about label quality. 0 of 1,044 judge windows failed. The 3,403 and 3,425 differ because 3,403 counts only chunks where the judge also gave a verdict of its own. No judge was checked against human labels or against Gemini.

The segmentation has one check: the second judge family of AMENDMENT-9 (above), now with the retrained probes too (AMENDMENT-11). It keeps 101 of the 144 mixed traces and agrees on 0.866 of the 2,129 chunks both judges mark, so the segmentation is a real source of variation in the within-trace result.

Raw verdicts are the sealed judge's replies for paragraph chunks before merging: 21,754 for all 500 traces (14,605 for ids 0 to 338 and 7,149 for ids 339 to 499), merged into 3,562 labeled chunks; ids 0 to 11 hold 2,162 of them (results/count-ledger.json). Those three raw counts in the rerun record and the determinism check are subsets of the same 21,754.

Rule relabel (AMENDMENT-6, descriptive): the last boxed or "answer is" statement in each of the sealed judge's merged chunks, graded by math-verify, labels 650 of 3,425 cohort chunks and agrees with the stored label on 0.886 of them. Only 20 traces and 48 pairs then hold both classes, below the sealed floor of 60 traces and 500 pairs, so its within-trace AUC of 0.417 is descriptive. This tests the correctness labels on the sealed judge's segmentation, not the segmentation itself. The second implementation checked only the count identities of this relabel, not the labels or the 0.886.

Ids 0 to 11 were labeled in two separate runs on the shared judge server. They have identical labels on 12 of 12 traces, 108 of 108 chunks and 2,162 of 2,162 raw verdicts (descriptive).

## Clean rerun and validation

The full clean rerun matched (label: clean rerun). A fresh environment built from the lockfile with no package cache relabeled all 500 traces and rescored them. Every chunk label matched, 3,562 of 3,562, and the largest probe score difference was 0.0. The cohort headline values match cohort-run-4 to every printed digit. Both runs used the same bootstrap streams, so the equal intervals follow from equal inputs and are not extra evidence. Split by judge server (AMENDMENT-5, descriptive): ids 0 to 338 agree on 339 of 339 traces, 2,512 of 2,512 chunks and 14,605 of 14,605 raw verdicts; ids 339 to 499 agree on 161 of 161 traces, 1,050 of 1,050 chunks and 7,149 of 7,149 raw verdicts. This is one pair of runs, so it says the pipeline is deterministic on this build. It says nothing about run-to-run noise in general.

How the rerun got its name and its resume, which AMENDMENT-5 does not cover: AMENDMENT-5 names the rerun directory cohort-rerun-1. That attempt failed in the environment build (a wheel download timed out) before writing any label or score, and the sealed launcher refuses to reuse an existing log or environment directory, so the second attempt ran as cohort-rerun-2 in private/rerun-env-2 with a longer download timeout and up to 3 build tries; method, judge server and comparison unchanged (results/cohort-rerun-1.disposition.json). Its score phase was interrupted by a laptop reboot after 203 of 498 traces and resumed in the same environment with `validate/resume_rerun2_score.sh`, which skips traces already scored and does not relabel. Neither step was written as an amendment; both are recorded in results/rerun.json and results/cohort-rerun-1.disposition.json.

A second implementation (label: separately implemented local validation, `validate/validate_cohort_v2.py`, numpy and the standard library only, no package code) recomputed every point metric, probe and question-only scores from the stored features, the label merge rule, cohort membership and the outcome rule. On the cohort run, 79 of 79 checks passed and 21 of 21 planted corruptions were rejected. On the rerun directory, 73 of 73 checks passed and 19 of 19 were rejected; the 6 checks and 2 corruptions fewer are the resume and parked-prefix ones, which do not apply to a fresh relabel. For AMENDMENT-6, `validate/validate_amendment6.py` passed 89 of 89 checks with 12 of 12 corruptions rejected, and the downstream rerun of its extras matched on 118 of 118 fields.

AMENDMENT-7 clean rerun of the padded arm (label: clean rerun, within tolerance, not exact). AMENDMENT-7 seals a 20-trace subset of the mixed traces (numpy `default_rng(2917)`; 154 chunks) to be re-extracted in a fresh environment and compared score by score, plus a second run of the corrected analysis on the stored scores. The chain (`validate/clean_rerun_a7.sh`) built a fresh venv from the lockfile with no package cache (private/rerun-env-4) and ran both through `prt heavy`. The venv build ran from 07:18 to 08:31 IST on 12 Dec; the re-extraction then waited for a model slot, wrote its first feature file at 09:27 and finished at 10:02.

- Corrected analysis on the stored scores (a downstream rerun): matched on 125 of 125 fields, largest difference 0.0 (results/amendment-7-rerun.json). Same code, inputs and resampling streams, so this shows the analysis is reproducible, not the features.
- Re-extraction of the 20 traces: token lengths, pads and batch cells equal on all 154 chunks. Probe scores are bit-equal on 1 of 20 traces (51 of 154 chunks); the largest chunk score difference is 0.015 and the largest float16 feature difference 1.25. On the 20 traces, pooled AUC is 0.700 in the first run and 0.698 in the rerun, pair-weighted within-trace AUC 0.507 and 0.505; the largest AUC difference, 0.0025, is inside the sealed 0.005 tolerance. By AMENDMENT-7's rule this is reported as within tolerance, not exact (results/pad-subset-rerun-1/compare.json).
- Second implementation of that comparison (`validate/validate_pad_subset_rerun.py`, no package code): 96 of 96 checks passed and 4 of 4 planted corruptions were rejected (results/pad-subset-rerun-1-validation.json).
- Why the scores differ (label: diagnosis, stored scores only, `validate/diagnose_pad_subset_rerun.py`): the extractor keeps one cache of pad-token keys and values per process and extends it in blocks of 1,024 positions from its current length, so the block split depends on which traces ran earlier in that process. The first run extracted all 144 mixed traces in one process; the rerun extracted only the 20. The first split that differs is positions 8,192 to 8,690 in the first run against 8,192 to 8,384 in the rerun. Replaying both splits from the stored pad counts predicts which chunks are bit-equal with no error on 154 of 154 chunks: the 51 equal chunks all have at most 8,066 pads and the 103 others at least 8,279 (results/pad-subset-rerun-1-diagnosis.json).

The full 12.2-hour re-extraction of the padded arm was not repeated, by design.

AMENDMENT-8 to AMENDMENT-12 and the ruling 1 diagnostics (label: separately implemented local validation; downstream rerun, exact). Every rerun in this list starts from frozen intermediates (stored scores, or stored labels, features and probes) in a fresh environment built from the lockfile with no package cache; no judge call and no feature extraction was repeated.

- AMENDMENT-8: `validate/validate_amendment8.py`, written from AMENDMENT-8.md and the raw score files with no package import and its own resampling stream, recomputed every point, count and curve of both layouts and all three thresholds to 1e-9, with its bounds within 0.01 of stored stream 0 (results/amendment-8-validation.json: 621 of 621 checks, 9 of 9 planted corruptions rejected). The downstream rerun (`validate/clean_rerun_a8.sh`) matched on 806 of 806 fields, largest difference 0.0 (results/amendment-8-rerun.json).
- AMENDMENT-9: `validate/validate_amendment9_10.py --arm a9` recomputed the mixed counts, merge-point agreement and both judges' AUCs from the stored labels, features and scores (results/amendment-9-validation.json: 95 of 95 checks, 6 of 6 planted corruptions rejected). The downstream rerun matched on 255 of 255 fields, largest difference 0.0 (results/amendment-9-rerun.json).
- AMENDMENT-10: the first validator kept a training chunk with a judge result but no math-verify decision or verdict (trace 411) as unlabeled where the sealed code merges it forward, so it failed 1 of 200 checks (results/amendment-10-validation.json, kept unedited); corrected, it passed 201 of 201 with 6 of 6 planted corruptions rejected (results/amendment-10-r2-validation.json). The downstream rerun of training and analysis matched on 298 of 298 fields and the five retrained probes are byte-identical (results/amendment-10-rerun.json).
- AMENDMENT-11: `validate/validate_amendment11_12.py --arm a11` (its own stream, default_rng(1112), and a sorted cumulative-sum AUC rather than the earlier validators' pairwise matrix) recomputed every point of the 12 cells to 1e-6, the across-judge range, both within-trace verdicts, the D rule and all 24 judge-effect sides (results/amendment-11-validation.json: 402 of 402 checks, 7 of 7 planted corruptions rejected, own-stream bounds within 0.0026 of stored stream 0). Downstream rerun: 1,149 of 1,149 fields, largest difference 0.0 (results/amendment-11-rerun.json).
- AMENDMENT-12: `--arm a12` checked the split, rows, positive rates, class weights and every point and margin reading under both judges (results/amendment-12-validation.json: 105 of 105 checks, 8 of 8 planted corruptions rejected). Training is checked by the downstream rerun, which retrained the five question-only probes byte-identical and matched on 228 of 228 fields (results/amendment-12-rerun.json).
- Ruling 1 diagnostics: `--arm r1` recomputed R1-a, the observed side of R1-b, R1-c and R1-d (results/ruling1-validation.json: 110 of 110 checks, 7 of 7 planted corruptions rejected); it did not recompute the R1-b simulation side. Downstream rerun: 132 of 132 fields, largest difference 0.0 (results/ruling1-rerun.json).
- The sealed clean-rerun chains for AMENDMENT-9 and AMENDMENT-10 (`validate/clean_rerun_a9_a10.sh`) built both fresh environments and then waited on a model slot held by another job. They were stopped with nothing run, and the same analysis command was run in the same environments by `validate/finish_rerun_a9_a10.sh` on the light lane (13 to 23 MB of features).

## What failed

- The first validation failed. On the 12-trace development slice it did not reject a planted feature change that moved a probe score by 0.0014, under its tolerance of 0.002 (results/dev-validation.json, kept). AMENDMENT-3 lowered the tolerance to 1e-5. The validator then passed 39 of 39 checks and rejected 12 of 12 corruptions (results/amendment-3-validation.json). The run outputs were not changed.
- The first AMENDMENT-10 validation failed 1 of 200 checks on the unlabeled chunk of training trace 411 and was superseded by a corrected validator (see Clean rerun and validation).
- In scratch runs of the AMENDMENT-11 and -12 validator, two planted corruptions (constant bias shifts) were not rejected, because a constant shift through a monotone sigmoid leaves every AUC unchanged; they were replaced by hidden-layer noise before the recorded runs (scratch outputs in private/scratch-a11v).
- Three earlier cohort runs stopped and are kept unedited. cohort-run-1 was killed after 12 of 500 traces. cohort-run-2 lost the judge server on its first call. cohort-run-3 hit the 600 s judge timeout after 330 traces. AMENDMENT-4 raised the timeout to 1,800 s with at most 2 retries and resumed from the 330 kept labels. AMENDMENT-5 moved the judge to a dedicated server with the same model digest.
- The first clean rerun attempt failed while building its environment (see Clean rerun).
- The AMENDMENT-6 whole-cohort analysis (analyze-full) exited 1 because its completeness check counted 2 cohort traces with no labeled chunk as missing (see the batch-layout section). It is kept unedited; AMENDMENT-7 corrects the check only.
- The AMENDMENT-7 clean-rerun chain's own comparison step exited 1: `validate/compare_rerun_a6.py` tried to read the text field `endpoints_of` as a number. The comparator (a validation tool, not sealed) now compares text fields exactly; rerun on the AMENDMENT-6 extras it still gives 118 of 118 fields, and the comparison of the AMENDMENT-7 analysis was then run by hand with the chain's own arguments (125 of 125 fields). The chain log keeps the failure (results/amendment-7-rerun.console.log).
- A relaunch of the AMENDMENT-9 chain exited 2 because its label phase had already finished; its run record is kept aside (see the judge-sensitivity section).
- The padded arm's 20-trace re-extraction is within tolerance, not bit-exact (see Clean rerun and validation).
- H1 is not met as sealed (see Primary result).
- AMENDMENT-10's sealed rule calls the pair-weighted within-trace result not stable to retraining (see Primary result).
- The pre-seal power simulation projected a within-trace half-width of about 0.04 for about 140 mixed traces; the observed one is 0.085 (diagnosed in Limits).

## Errata

Sealed files are never edited; each erratum is recorded here and, where noted, in PROTOCOL-ERRATA.md or a dated line in the file.

- AMENDMENT-6's first line says "Written 11 Dec 2026, about 05:40 IST", but its seal in results/freeze-amendment-6.json is 05:18:20 IST and the extras receipt is 05:30:19. It was written before 05:18:20.
- AMENDMENT-6 says the repository shows no other setting than batches of 64; the released README's example runs the same script with `--bs 16`, so that sentence is wrong.
- PROTOCOL.md, GAP.md and BASELINE_FIDELITY.md described the released extraction as right-padded and reading a trailing pad token. AMENDMENT-6 found left padding; dated errata are in GAP.md and BASELINE_FIDELITY.md, and PROTOCOL.md's is in PROTOCOL-ERRATA.md.
- PROTOCOL.md's category name for outcome rule b is not used (see Primary result and PROTOCOL-ERRATA.md).
- PROTOCOL.md's question asks how much of the pooled AUC comes "from ranking easy problems above hard ones", and GAP.md says a within-trace AUC near 0.5 means the pooled number "is mostly problem difficulty". With one sampled trace per problem, difficulty is not identified; read both as between-trace (trace-constant) signal (PROTOCOL-ERRATA.md and a dated line in GAP.md).
- AMENDMENT-9's reading rule says that if both second-judge lower bounds exceed 0.5, "the within-trace signal is not an artefact of the sealed judge's merge points". The two judges share the window prompt, the merge rule and math-verify, so the reading supported is narrower: the signal is not specific to one judge model's merge points. AMENDMENT-9 also says "disagreement bounds label noise"; no run here bounds label noise, and that clause is withdrawn (PROTOCOL-ERRATA.md).
- BASELINE_FIDELITY.md says a pooled AUC of at least 0.828 "counts as reproduced in direction and size". That tolerance admits Table 11's 0.84 and excludes Figure 2's 0.908, so clearing it is reported as a released-probe replay that approximately matches Table 11, not as a reproduction (dated line in BASELINE_FIDELITY.md).
- PROTOCOL.md and BASELINE_FIDELITY.md call the power floor, and GAP.md the tie margin, "pre-registered"; both are locally hash-sealed, not registered anywhere public.
- Earlier versions of this file said "does as well" for the question-only early-exit rule (now "no detected difference"), said each AMENDMENT-8 lower bound was below -0.02 (E8-3's is -0.014; it fails on its upper bound, 0.031), said pooled AUC "does not move" across judges, and called reruns from stored intermediates "clean reruns" (now "downstream reruns").

## Limits

- One model, one dataset and one sampled trace per problem. Nothing here speaks to other models, to other datasets or to the paper's transfer results.
- The within-trace AUC depends on the judge that segments the traces. For the released probe it is higher under the second judge by 0.015 to 0.186 (pair-weighted) and 0.004 to 0.123 (trace-weighted); across the retrained probes the pair-weighted value spans 0.563 to 0.672 over both judges. Only 101 of 144 mixed traces stay mixed. Neither judge is checked against human labels or Gemini labels, the two share most of the labeling pipeline, and so neither value is the true one.
- Labels and features differ from the authors' (see the replay). No run uses Gemini labels. At the rebuilt padded layout the within-trace AUC is 0.573 against 0.587 pair-weighted and 0.624 against 0.620 trace-weighted, with no difference detected.
- Retraining covers five seeds of one recipe on one split, trained on the sealed judge's labels only. No probe was trained on the second judge's labels, and no retrained probe was scored at the padded layout.
- The question-only probe (AMENDMENT-12) shares the chunk probe's recipe, rows and labels; a recipe tuned for the question vector might do better or worse. The chunk-minus-question interval (0.008 to 0.061) excludes 0 but not a difference as small as 0.02.
- The padded arm uses batches of 64. The released README's example for MATH-train uses `--bs 16`, so the batch size behind the released probe is not certain. No run here tests batches of 16.
- The padded arm's scores depend on extraction order for chunks with more than about 8,192 pads (most of them; the cohort median is 11,874), through the extractor's pad cache; in the 20-trace rerun this moved chunk scores by up to 0.015 and the AUCs by up to 0.0025. The sealed padded numbers come from the first run's order.
- Label noise is not bounded. Label flips that are independent of the score pull a within-trace AUC toward 0.5; noise that depends on the score or the segmentation can move it either way. Which judge's value is nearer the truth is not measured.
- Early exit is replayed with intervals about 2 accuracy points wide; it cannot show a small probe advantage or rule one out. The end-of-generation version (R1-d) mixes chunk labels and final-answer labels.
- Within-trace evidence comes from 144 of 484 traces under the sealed judge, and from fewer in effect. Ruling 1 (R1-b, post hoc): the 3,892 pairs have a median of 8 and a maximum of 609 per mixed trace, and the busiest tenth of the traces hold 59% of the pairs, so pair weighting gives 22.3 effective traces (design effect 6.46). The pre-seal simulation's generator gives 139.9 (design effect 1.04) with a similar spread of per-trace AUCs (weighted sd 0.207 observed against 0.216). That pair concentration explains why the observed half-width (delta method 0.086, bootstrap 0.085) is about twice the simulated 0.036 to 0.04. The second implementation recomputed the observed side only.
- The novelty search covered 6 sources, not 10. The closest work, Bulut (arXiv 2609.03436, quote checked verbatim against the v1 PDF), states this test on this paper as a prediction, that "adding a question-only baseline and a within-problem evaluation will substantially shrink the reported gaps", and does not run it. The result here is consistent with that prediction.

## Unrun

- A second judge used for the MATH-train training labels, so a probe trained on the second judge's labels (no amendment covers it; it needs about 1,000 more judge-labeled traces).
- Full re-extraction of the padded arm (about 12.2 hours): not repeated.
- The padded layout at batches of 16 (the released README's example).
- Right-padded layout arm: not implemented. At that layout it would need 46,450,727 pad tokens of forward passes, against 21,193,164 prompt tokens for the left-padded arm.
- Judge accuracy against human labels or Gemini 2.0 Flash labels. Not run (Gemini is paid).
- Repeating the AMENDMENT-9 and AMENDMENT-10 judge calls and feature extraction in a fresh environment; only their analysis and training were rerun. The first runs took from 11:15 IST on 12 Dec to 22:20 that day and to 10:05 on 13 Dec, waits for model slots included.
- A second implementation of the R1-b simulation side (the pre-seal generator).
- A rule-relabel within-trace AUC interval (descriptive at 0.417, below the floor).
- The remaining 4 sources of a 10-paper novelty search.
