# Amendment 6: the released probe scored at the authors' batch layout (pad-position arm), plus intervals for the controls

Written 11 Dec 2026, about 05:40 IST, before any feature of this arm was computed on an evaluation-cohort trace. PROTOCOL.md and AMENDMENT-1 to AMENDMENT-5 are unchanged; `prt check-seal` passes for all four earlier seals. No label is remade: every number below uses the stored labels of `results/cohort-run-4/labels.jsonl`, and no judge is called.

## Why

A 10-model review of the package raised one alternative explanation that no run addresses. The released probe was trained on states from the authors' `src/get_representation.py`, which batches 64 chunk prompts, pads them with `tokenizer(batch_prompts, return_tensors='pt', padding=True)`, calls `model(input_ids, output_hidden_states=True)` with no attention mask and keeps `hidden_states[-1][:, -1, :]`. This study reads the state at each prompt's last real token, alone, with no padding (PROTOCOL.md, Methods step 3). If the probe depends on the padded layout, both the pooled AUC and the within-trace AUC of this study could differ from what the authors' own pipeline gives on the same chunks.

## What the released layout is, checked against the released files

- Files: `get_representation.sh` runs `--file_size 50 --bs 64`, so the labeled file is cut into slices of 50 questions by line, and batches of 64 prompts are formed inside each slice, in question order and then chunk order; the last batch of a slice is short. `test_probe.sh` reads `model_embeds/<model>_math_500`, built by the same script; I assume the same `--file_size 50 --bs 64` for MATH-500, since the repository shows no other setting.
- Padding side. The review assumed right padding, which would put trailing pad tokens at position -1. That is not what this tokenizer does. `tokenizer_config.json` of the model (revision ad9f0ae) sets no `padding_side`; its class is `LlamaTokenizerFast`, which sets `padding_side = "left"` (transformers 4.56.2, `models/llama/tokenization_llama_fast.py` line 121; loading the tokenizer here reports `left`, pad id 151643, the end-of-sentence token). The released `requirements.txt` pins no transformers version; I did not check which version introduced the class default. With left padding, position -1 is the prompt's own last real token, but the prompt is preceded by L - n pad tokens, where n is its length and L the longest prompt in its batch, and with no attention mask every real token attends to those pads and sits at absolute position (L - n) + its offset.
- So the arm implemented here is the left-padded layout. A right-padded arm is not implemented (`PadExtractor` raises for it) and stays unrun: at this layout it would need 46,450,727 pad tokens of forward passes for all 3,562 chunks, against the 21,193,164 prompt tokens of the left-padded arm.

## Method

1. Batch lengths: from the `token_lengths` of `results/cohort-run-4/scores.jsonl` (the same prompt text, tokenized the same way), lines 0 to 499 in order (every trace keeps its line; the 2 traces with no labeled chunk contribute no prompt), 10 slices of 50, batches of 64 (`src/pad_layout.released_batches`). The extractor tokenizes every prompt again and stops if a length differs.
2. Features (`src/pad_layout.PadExtractor`, `scripts/score_pad.py`): for a prompt of n tokens in a batch of longest L, the final-norm last-layer state at its last token after L - n leading pad tokens, positions 0 to L - 1, no attention mask; bfloat16 on MPS as before. Pads come first and attend only to pads, so the key and value cache of p pads is the same for every prompt: it is computed once and cut to p for each prompt, and the prompt's tokens run on top of it in blocks of 1,024. This is exact up to floating-point order.
3. Scores: the released probe, unchanged (`src/probe.py`). `probe_question_only` is copied from cohort-run-4 (the released layout has no question-only state), so the sealed `scripts/analyze.py` reads the new `scores.jsonl` unchanged.
4. Order: phase `mixed` first, the 144 evaluation-cohort traces with both a right and a wrong chunk (1,493 chunks, 11,624,536 prompt tokens); then phase `rest`, every other trace with a labeled chunk (2,069 chunks, 9,568,628 prompt tokens). Of the 3,562 chunks, 61 are the longest of their batch and get no pad.

Check before the seal, on development-slice traces only (`scripts/pad_check_dev.py`, `results/dev/pad-layout-check.json`): for traces 28, 367 and 337 (24 prompts, batches of 1,860, 1,977 and 2,722 tokens) the released computation itself (tokenizer padding, no mask, read -1, one batched forward) against step 2: minimum cosine 0.99995, 0.99995 and 0.99996; largest probe probability difference 0.0018, 0.0023 and 0.0130. Throughput: 743 to 924 prompt tokens a second on those short prompts, 437 a second for a 16,324-token prompt after 8,000 pads (trace 94).

## Endpoints of this amendment

All intervals: problem-cluster percentile bootstrap, 10,000 resamples, resampling streams 0, 1 and 2, copies never pair (`src/metrics.cluster_bootstrap`); stream 0 is reported and the other two must agree within 0.01 on each bound, as in PROTOCOL.md. Paired differences use one resample for both arms.

- A6-1 (lead): pair-weighted within-trace AUC of the pad arm on the evaluation cohort, beside the last-real-token arm (0.587, 0.491 to 0.662). Traces with one class have no within-trace pair, so this number is complete after phase `mixed`.
- A6-2: pooled AUC and D = pooled minus within-trace, pad arm, on the whole evaluation cohort (after phase `rest`, `amendment-6-full.json` and the sealed `analysis-cohort.json`), and on the 144 mixed traces (after phase `mixed`, `amendment-6-mixed.json`), each beside the last-real-token arm on the same traces.
- A6-3: pad minus last-real-token, paired, for pooled AUC, within-trace AUC and D, on the same two sets.
- Fidelity on all 500 traces for the pad arm (S1 of PROTOCOL.md) from the sealed `analyze.py --subset all`.

Reading rules, fixed now:

1. If the pad arm's within-trace interval lower bound is above 0.5, the statement "within one trace the released probe is not shown to beat chance" depends on the feature layout, and both arms are reported with the pad arm named as the authors' layout.
2. If the pad arm's within-trace interval includes 0.5, the statement holds at the authors' layout.
3. A6-3 within-trace interval excluding 0: the layout changes within-trace ranking. Inside plus or minus 0.05: the arms agree within the margin. Otherwise: no difference detected and none ruled out.
4. PROTOCOL.md's outcome rules (a) to (e) are applied to the pad arm's cohort D and within-trace AUC as a category label only; the primary endpoint of PROTOCOL.md stays the last-real-token arm.

## Secondary measures added (no model, from stored files)

`scripts/amend6_analysis.py --stage extras`, from cohort-run-4 on the evaluation cohort, all with intervals as above:

- trace-weighted within-trace AUC (point 0.620 in `analysis-cohort.json`, no interval so far);
- question-only pooled AUC (0.809) and trace-mean pooled AUC (0.860), and the paired trace-mean minus probe pooled AUC (0.860 against 0.838);
- pooled AUC and D on the 144 mixed traces alone;
- chunk positive rate on the cohort and on all 500 traces (for a test-against-test comparison with the paper; the paper's test-set rate is not computed by this script);
- rule relabel: `src/labeling.rule_label` (sealed under PROTOCOL.md: the last `\boxed{}` or "answer is" statement in the chunk, decided by math-verify) applied to each of the judge's merged chunks; agreement with the stored labels; pair-weighted within-trace AUC of each arm on the traces that have both classes under the rule labels. Floor as in PROTOCOL.md (60 traces, 500 pairs); below it the numbers are descriptive. This tests the correctness labels on the judge's segmentation, not the segmentation itself; a second segmentation needs new features and is unrun.

The mixed and full stages repeat the rule relabel for the pad arm.

## What this does not change or answer

- Bootstrap resampling streams are not model seeds. The bar item "more seeds than the paper" needs retrained probes and stays unmet; retraining on MATH-train needs judge labels for the 1,000 training traces (at the measured 52.8 s per trace, about 14.7 hours of judging) and is unrun.
- The authors' 4-bit NF4 CUDA features against bfloat16 MPS features: unchanged and untested.

## Costs and launch

At the measured 437 to 924 tokens a second: phase `mixed` about 3.5 to 7.4 hours, phase `rest` about 2.9 to 6.1 hours, then about 1 hour of analysis. Peak memory about 8 GB (model 3.5 GB, pad cache up to 32,517 tokens about 0.9 GB, block activations), declared as `PRT_HEAVY_GB=8`.

`scripts/launch_amendment6.sh`, started detached in its own session, runs, from `toolkit/`:

1. `PRT_HEAVY_GB=8 python3 -m prt heavy -- environment/.venv/bin/python scripts/run_amendment6.py --run pad-arm-1 --phase mixed` (steps `extract-mixed`, `analyze-mixed`);
2. on exit 0, the same with `--phase rest` (steps `extract-rest`, `analyze-all`, `analyze-cohort`, `analyze-full`);
3. the sealed `scripts/write_run_record.py`, which writes `results/pad-arm-1.run-record.json` (`results/extension-run.json` exists and is not edited).

Log: `results/pad-arm-1.console.log`. Each step keeps one gzip receipt in `results/pad-arm-1/receipts/` and a line in `progress.jsonl`. The extras phase is light and runs directly: `environment/.venv/bin/python scripts/run_amendment6.py --run pad-arm-1 --phase extras` (receipt in `results/amendment-6-extras/receipts/`, output `results/amendment-6-extras.json`).

Interruption: if `extract-mixed` is stopped before it returns (reboot, kill), it leaves no receipt, and `--phase mixed --resume` continues in the same directory; `score_pad.py` skips traces already in `scores.jsonl`. `--resume` refuses if any receipt exists. Any other failure keeps its receipt and needs a new amendment and run directory.

A second implementation and a clean rerun of this arm belong to the validation stage; they are not in this chain.

## Exposure after the protocol seal

Before writing this file I read, for all 498 traces with a labeled chunk, the stored `token_lengths` (to size batches and pads) and the count of mixed cohort traces (144, already reported), and I ran the development-slice check above, which computed probe scores at the pad layout for dev traces 28, 367, 337 and a state for trace 94 (all in the development slice). No pad-arm feature or score of an evaluation-cohort trace was computed or seen. Recorded in `results/exposure-ledger.md`.

## Sealed under this amendment

`results/freeze-amendment-6.json` (label `amendment-6`) hashes this file, `src/pad_layout.py`, `scripts/score_pad.py`, `scripts/amend6_analysis.py`, `scripts/run_amendment6.py`, `scripts/launch_amendment6.sh`, `scripts/pad_check_dev.py` and `tests/test_amendment6.py`. `run_amendment6.py` refuses to start if any of the four seals fails. Tests: 54 of 54 pass (48 earlier plus 6 new: batch layout per slice and batch, traces without chunks, paired difference of identical arms is 0 with a 0 interval, its sign, the seal refusal, and the runner's directory and resume refusals).
