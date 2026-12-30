# Protocol: does the released correctness probe rank chunks within a trace, or problems?

## Status at registration

UNRUN; locally frozen on 9 Dec 2026 by `python3 -m prt seal`. Nothing in the evaluation cohort has been labeled or scored. Pre-seal exposure is listed in `results/exposure-ledger.md`. The development-slice baseline (12 traces) ran before the seal; its numbers and the discriminating-power check are in BASELINE_FIDELITY.md, Verdict.

## Question

For DeepSeek-R1-Distill-Qwen-1.5B on MATH-500, how much of the released MATH probe's pooled ROC-AUC comes from ranking right chunks above wrong chunks inside the same trace, as early exit needs, and how much from ranking easy problems above hard ones?

## Hypothesis

H1: pooled AUC minus within-trace AUC is at least 0.10, and within-trace AUC is above 0.5. Mechanism: the chunk-end state carries problem-level information echoed from the prompt as well as information about the chunk's own answer; holding the trace fixed removes the first. The alternative outcomes are listed under Analysis plan.

## Data

- Traces: the 500 released MATH-500 completions of R1-Distill-Qwen-1.5B (temperature 0.6), file sha256 b366d3a18223b760deb64acda6596bcf8d071fad730c4c4a6071e5da597d2e9b. One trace per problem, as released.
- Reference answers: the `answer` field of the same file (MATH-500, HuggingFaceH4 revision 6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be).
- Probe: the released MATH-train probe for this model, safetensors sha256 57a9180afe0dc23455e01d320e1efcb02e6d8fcd7a6604ac2918bf6fd2fe53e4.
- Model: deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B at ad9f0ae0864d7fbcd1cd905e3c6c5b069cc8b562, bfloat16, MPS.

## Evaluation cohort

- Rule fixed now: all 500 traces minus the 12-trace development slice (numpy default_rng(291), ids 22, 24, 28, 64, 94, 120, 139, 194, 237, 272, 337, 367) and the 2 traces read during smoke tests (10, 21): 486 traces. Traces that end with no labeled chunk drop out by construction; their count is reported.
- The baseline fidelity numbers are computed on all 500 traces (the paper's test set), reported separately.
- The development slice was used before the seal for the pipeline check and the discriminating-power check; it is never pooled into the primary endpoint.

## Methods

1. Chunk each trace with `src/chunking.py` (the paper's keyword rule; released joining behaviour kept).
2. Label with `src/labeling.py`: qwen2.5:7b-instruct-q4_K_M through Ollama (temperature 0, seed 0, context 32,768) reads windows of 25 chunk endings (500 characters each; identical consecutive chunks shown once) and lists the chunks that reach a result. math-verify 0.8.0 decides correctness when it parses both the result and the reference; otherwise the judge's verdict is used; unanswered chunks merge forward and trailing unanswered chunks are dropped.
3. Extract with `src/features.py`: final-norm last-layer state at the last real token of the prompt plus merged chunks 1..i plus a blank line, in the released raw prompt format; and the same state at the end of the prompt alone (question-only).
4. Score both with the released probe (`src/probe.py`), unchanged.
5. Compute metrics with `scripts/analyze.py` (`src/metrics.py`).

Runner: `scripts/run_cohort.py --run cohort-run-1`, which checks the seal, refuses an existing run directory, runs steps 1 to 5 with one gzip receipt per step, and logs progress in JSONL.

## Control

All controls use the same chunks, labels and features as the probe.

- Trace-mean probe score: each chunk gets the mean probe score of its trace. It cannot rank within a trace, so its pooled AUC shows how much of the probe's pooled AUC is reachable from between-trace information alone.
- Question-only probe score: the released probe applied to the question-only state. Same between-trace role, from the prompt alone.
- Chunk position (index within the trace): the strongest label-free within-trace rule available; right answers may simply come later.
- A trained question-only classifier is not used: training it needs MATH-train labels, which this protocol does not make (see Unrun).

## Primary endpoint

D = pooled ROC-AUC minus pair-weighted within-trace ROC-AUC of the released probe, on the evaluation cohort. Within-trace AUC is the fraction of same-trace (right chunk, wrong chunk) pairs where the right chunk scores higher, ties counted one half, all pairs weighted equally. Numerical target for H1: D at least 0.10 with the 95% interval lower bound above 0.05, and the within-trace AUC interval lower bound above 0.5.

## Analysis plan

- Independent unit: the problem (one trace each). All intervals are problem-cluster bootstrap percentile intervals, 10,000 resamples, each resampled copy of a trace given its own id so copies never pair. Three bootstrap seeds (0, 1, 2); the reported interval is seed 0 and the other two must agree within 0.01 on each bound.
- Minimum detectable effect and sample size: the development slice had 4 of 12 traces with both classes; projected to 486 traces, about 160 such traces and 3,400 within-trace pairs. The simulation in `scripts/power_sim.py` gives a 95% half-width of about 0.04 to 0.05 for D at that size, so a minimum detectable D of about 0.06 at 80% power. Pre-registered floor regardless: at least 60 traces with both a right and a wrong chunk and at least 500 within-trace discordant pairs in the cohort. Below the floor, the primary endpoint is reported as inconclusive (underpowered) and only descriptive numbers are given.
- Equivalence margin for a tie: plus or minus 0.05 on D.
- Outcome rules, applied in this order: (a) floor not met: inconclusive. (b) Within-trace AUC interval includes 0.5 and D lower bound above 0.10: difficulty-dominated. (c) D lower bound above 0.05 and within-trace lower bound above 0.5: H1 supported (partial within-trace signal). (d) D interval inside plus or minus 0.05: tie, chunk-level signal intact. (e) Anything else: inconclusive.
- Method: as in Methods; no retraining, no threshold tuning, no exclusion after labeling except traces with no labeled chunk.

## Secondary measures

- S1 fidelity on all 500 traces: pooled ROC-AUC, ECE (10 equal-width bins), Brier, accuracy at 0.5, chunk count, positive rate; compared to the paper under the tolerance in BASELINE_FIDELITY.md.
- S2 within-trace AUC with each trace weighted equally (mean of per-trace AUCs).
- S3 within-trace AUC of the probe minus within-trace AUC of chunk position, with interval.
- S4 pooled AUC of the trace-mean score and of the question-only score.
- S5 label audit: agreement of the judge's own verdict with math-verify on chunks where both decide; fraction of labels from each source.
- S6 fraction of all discordant pairs that are within-trace (the weight of the within component in the pooled AUC).

## Costs

- Labeling: measured on the development slice at 757 s for 12 traces (25 windows, about 30 s each with other jobs sharing the machine); scaled by raw chunk count, about 9.7 hours for 500 traces. Needs an overnight heavy slot. 0 dollars.
- Feature extraction: measured at 131 s for 12 traces (longest 16,324 tokens), about 1.5 hours for 500.
- Bootstrap: 4 statistics x 3 seeds x 10,000 resamples on CPU, estimated under 20 minutes.
- Disk: features for 500 traces at float16, about 30 MB; labels under 100 MB.

## Rerun tolerance

A clean rerun (`--run cohort-rerun-1`) must reproduce labels exactly (temperature 0 and seed 0 are expected to be deterministic on the same Ollama build; if they are not, the label agreement rate is reported and the rerun's endpoint must be within 0.02 of the first). Probe scores may differ by floating-point noise on MPS: pooled and within-trace AUC must agree within 0.005. Bootstrap bounds must agree within 0.01.

## Failure handling

- A step that fails keeps its receipt and log; corrections go in `AMENDMENT-<n>.md` with a new run directory, never by editing a finished run.
- Judge windows with unparseable output count as no result for their chunks; the number of failed windows is reported; above 5% of windows, the run is reported with that caveat and a rerun of failed windows only is an amendment.
- Label audit (S5) agreement below 0.67 makes the labels too noisy: the primary endpoint is reported as inconclusive.
- A trace that does not tokenize prefix-consistently is run per chunk (handled in code); out-of-memory on the longest traces is an amendment (smaller block size), not an exclusion.

## Validation scope

- Validated by tests before the seal: AUC against scikit-learn with ties, within-trace AUC of a trace-constant score equals 0.5, cross-trace pairs ignored, bootstrap copies never pair, ECE and Brier arithmetic, chunk split and merge rules, judge output parsing, prefix planning, probe arithmetic, runner refusals.
- Not validated: the judge's accuracy against human labels or against Gemini 2.0 Flash; the equality of bfloat16 MPS features with the authors' NF4 CUDA features; the padded-feature variant.

## Unrun

- The sealed cohort run, with PKG the package root and the toolkit next to the projects folder: `cd $PKG/../../toolkit && python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_cohort.py --run cohort-run-1`
- The clean rerun: same command with `--run cohort-rerun-1`.
- Pad-position feature variant (reconstructing the released batch layout of 64 prompts with right padding and no attention mask): not implemented.
- Probes retrained with five seeds on MATH-train and a trained question-only classifier: need judge labels for 1,000 MATH-train traces (estimated 2 to 3 hours of judging); not in this protocol.
