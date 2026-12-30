# Baseline fidelity

Written on 9 Dec 2026 before any baseline number was computed. The Verdict section is filled after the development-slice run.

## Reported

R1-Distill-Qwen-1.5B, probe trained on MATH-train, tested on MATH-500 (arXiv 2504.05419v1):

- ROC-AUC 0.908: Figure 2, bar height read from the vector figure file in the arXiv source bundle. Table 11's in-distribution diagonal gives 0.84 for the same setting; the diagonals of Tables 11 to 15 are identical across five models and match the Llama 8B table, so 0.908 is taken as the target and 0.84 is reported next to it.
- ECE 0.04 and Brier 0.12: Table 1.
- Accuracy 0.84, precision 0.84, recall 0.88, macro F1 0.83 at threshold 0.5: Table 9.
- 495 test problems, 4,089 test chunks, 68.46% positive training chunks: Table 4.

## Ours

- Traces: the released MATH-500 completions (500 rows), unchanged. All 500 are chunked; the paper's 495 is consistent with five traces lost to judge output that failed to parse (the released code drops those and has no other discard rule), but that is an inference.
- Chunking: the paper's rule, reimplemented (spaCy token matcher on the seven keywords, tokenizer only; the released script runs the full pipeline, which gives the same matches for lowercase token patterns). The released script's habit of joining the final chunk's paragraphs with a space is kept.
- Labels: re-made. The paper sends every chunk of a trace to Gemini 2.0 Flash in one call. Here qwen2.5 7B instruct (Q4_K_M, Ollama, temperature 0, seed 0) sees the last 500 characters of each chunk, 25 chunks per call, with identical consecutive chunks shown once, and lists the chunks that reach a result. Correctness is decided by math-verify 0.8.0 when it parses both the result and the reference, otherwise by the judge. Chunks merge forward to the next answered chunk; chunks after the last answer are dropped (as in the released code).
- Features: bfloat16 weights on MPS (the paper: 4-bit NF4 with bfloat16 compute on CUDA). Same raw prompt string as the released extraction (two literal begin-of-sentence tokens plus the one the tokenizer adds). The feature is the final-norm state at the chunk's last real token. The released features sit at trailing pad tokens for most chunks; that variant is not reproduced in this stage. (Erratum, 12 Dec 2026 (fix round 2): that clause is wrong. The tokenizer pads on the left, so the released features sit at each prompt's own last token after leading pad tokens; AMENDMENT-6 and AMENDMENT-7 rebuild that layout, see FINDINGS.md.)
- Probe: the released MATH-train probe (16 hidden units, lr 0.001, wd 0.01, alpha 2.0), converted from its PyTorch pickle to safetensors with tensors checked equal. Scored as released; nothing retrained.
- Slice for this stage: 12 MATH-500 problems drawn with numpy default_rng(291) from 500, ids 22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367. The slice is excluded from the evaluation cohort of the extension.

## Tolerance

Stated before running.

- On the full 500-problem set (sealed run): ROC-AUC within 0.08 of 0.908 (so at least 0.828) counts as reproduced in direction and size under re-made labels; at least 0.75 counts as partly reproduced; below 0.75 is a discrepancy to explain before the extension result is interpreted. ECE at most 0.10 and Brier at most 0.20 count as calibrated in the paper's sense. (Erratum, 13 Dec 2026 (fix round 3): the 0.828 tolerance admits Table 11's 0.84 and excludes Figure 2's 0.908, so clearing it is reported as a released-probe replay that approximately matches Table 11 (0.836 against 0.84), not as a reproduction; Figure 2's 0.908 is not reproduced. The floor called pre-registered below is locally hash-sealed.)
- On the 12-problem development slice: no tolerance on the point value, because a 12-problem interval is too wide to test 0.908. The slice must show the pipeline runs end to end, a pooled ROC-AUC whose 95% problem-cluster interval excludes 0.5, and a positive chunk rate between 0.45 and 0.90 (the paper's training rate is 0.68).
- Label audit: agreement between the windowed judge and math-verify on chunks where both decide is reported; below 0.67 makes the labels too noisy for the extension (see PROTOCOL.md, Failure handling).

## Verdict

Development slice, run 9 Dec 2026 02:08 to 02:23 under `prt heavy` (`scripts/dev_baseline.sh`; receipts in `results/dev/receipts/`, outputs `results/dev/labels.jsonl`, `scores.jsonl`, `analysis.json`). Label: actual local execution, released-output replay of the probe on re-made labels and features.

| Measure (12 traces, 92 merged chunks) | Ours | Paper (full MATH-500) |
|---|---|---|
| Pooled ROC-AUC | 0.862, 95% cluster interval 0.512 to 0.938 | 0.908 (Figure 2); 0.84 (Table 11) |
| ECE | 0.084 | 0.04 |
| Brier | 0.151 | 0.12 |
| Accuracy at 0.5 | 0.804 | 0.84 |
| Merged chunks per trace | 7.7 | 8.3 (4,089 over 495) |
| Positive chunk rate | 0.50 | 0.68 (training set) |

Against the tolerance stated before the run: the pipeline ran end to end (12 of 12 traces labeled and scored, 0 failed judge windows, 0 prefixes needing a separate pass); the pooled interval excludes 0.5 (lower bound 0.512); the positive rate 0.50 is inside 0.45 to 0.90; judge and math-verify agree on 72 of 86 chunks where both decide (0.84, above 0.67). Verdict: within the development-slice tolerance. The point estimate is 0.046 below 0.908, inside the 0.08 band set for the full run, but 12 traces cannot test that band; the full-set fidelity check is part of the sealed run. The lower positive rate (0.50 against 0.68) means the local labels mark more chunks wrong than Gemini did, or that the judge finds fewer answered chunks in traces that end right; this is unresolved.

Discriminating-power check (before the seal):

- Traces with both a right and a wrong chunk: 4 of 12 (ids 94, 120, 272, 367), giving 83 within-trace pairs out of 2,116 discordant pairs (3.9%). The pooled AUC on this slice is almost entirely between-trace ranking, which is the confound the extension measures.
- Development numbers, too small to interpret and outside the cohort: within-trace AUC 0.651 (interval 0.360 to 0.917); chunk position within trace 0.819; trace-mean probe pooled AUC 0.850; question-only probe pooled AUC 0.816.
- Projected to the 486-trace cohort at the slice's rate: about 160 mixed traces and about 3,400 within-trace pairs, above the pre-registered floor (60 traces, 500 pairs).
- Simulation (`scripts/power_sim.py`, `results/power-sim.json`, authored diagnostic, 3 replicates of 300 bootstrap draws per cell): with about 140 mixed traces the 95% half-width is about 0.04 for the within-trace AUC and 0.04 to 0.05 for D; with about 70 it is about 0.05 to 0.06; with about 35 to 40 it is about 0.07. At the projected cohort the design resolves D = 0.10 from the tie margin of 0.05 (minimum detectable D at 80% power about 0.06). The design is kept; no change before the seal.
- Measured costs replace the estimates in PROTOCOL.md: labeling took 757 s for 12 traces (25 windows, about 30 s each with other jobs on the machine); scaled by raw chunk count (473 of 21,754) the full 500 traces need about 9.7 hours of judging. Feature extraction took 131 s for 12 traces, about 1.5 hours for 500.
