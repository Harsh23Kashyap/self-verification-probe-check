# Ideas

## Candidates

1. Within-trace AUC of the released probe against its pooled AUC, with label-free controls (the trace-mean probe score and the probe applied to the question-only hidden state) and a chunk-position control. Uses only released traces and the released probe; cost is labels plus one forward pass per trace.
2. Pad-position audit: score the released probe on features taken at the chunk's last real token versus at trailing pad tokens (the layout the released extraction produced). Tests whether the probe depends on an extraction artifact.
3. Early-exit replay within trace: for each trace, does the first chunk over threshold carry a right answer more often than a random chunk of the same trace, and more often than the chunk a position rule picks.
4. Retrain the probe with five seeds on MATH-train with re-made labels, to put an interval on the paper's single-seed numbers and to train a question-only probe on the same data.
5. Judge sensitivity: score the same probe against labels from the local judge alone, from math-verify alone, and from their agreement set, to bound how much label source moves the AUC.
6. Domain transfer at matched difficulty: compare the MATH-trained probe on GSM8K and AIME after matching problems on question-only predicted difficulty, to test whether the reported transfer drop is a difficulty shift.

## Novelty check

About 10 minutes, web search (Exa) on 9 Dec 2026; arXiv API searches returned HTTP 429.

- Bulut, arXiv 2609.03436v1, https://arxiv.org/abs/2609.03436v1: full text read for the parts that cite this paper. States the within-problem test on this paper as a "falsifiable prediction" and does not run it. Closest work.
- "Rethinking Reasoning Paths as Phase-Structured Trajectories", arXiv 2609.36461, https://arxiv.org/html/2609.36461: within-question AUC for final-correctness probes over multiple trajectories per question; not intermediate answers, not this probe.
- Yuan et al., "Hidden Error Awareness in Chain-of-Thought Reasoning: The Signal Is Diagnostic, Not Causal", arXiv 2605.09502, https://arxiv.org/html/2605.09502: within-problem control for an error probe over 5 traces per problem.
- "Temporal Predictors of Outcome in Reasoning Language Models", arXiv 2511.14773, https://arxiv.org/html/2511.14773: difficulty-stratified probe AUCs for final outcome; no within-trace evaluation of intermediate answers.
- "Operational Proto-Introspection in Looped Language Models", arXiv 2607.18553, https://arxiv.org/html/2607.18553: within-question correct and incorrect answer pairs for looped models.
- Pith machine review of the paper, https://pith.science/paper/2504.05419: notes the absence of judge validation; no experiment.

Result: no source found that evaluates this paper's released probe within a trace, or that uses the intermediate-answer structure (several labeled chunks inside one trace) to separate within-trace from between-problem ranking. Candidate 1 is new as an experiment, though its question is posed by Bulut.

## Chosen hypothesis

Candidate 1, with candidate 2 as a fidelity check inside the baseline and candidate 5 as a secondary measure.

Mechanism: the last-layer state at a chunk end carries information about the problem (its type and difficulty, echoed from the prompt) as well as about the chunk's own answer. A pooled AUC rewards both; a within-trace AUC holds the problem fixed, so it rewards only the second.

Hypothesis H1: on MATH-500 traces of R1-Distill-Qwen-1.5B, the released MATH probe's pooled AUC exceeds its within-trace AUC by at least 0.10, and the within-trace AUC is still above 0.5.

Outcomes that can be told apart, using the pooled minus within-trace difference D and its problem-cluster 95% interval:

- Difficulty-dominated: D interval above 0.10, and within-trace AUC interval includes 0.5. The probe ranks problems, not chunks.
- Partial (H1): D interval above 0.05 and within-trace AUC interval above 0.5.
- Chunk-level signal intact: D interval inside the tie margin of plus or minus 0.05.
- Inconclusive: any other pattern, or the discriminating-power floor in PROTOCOL.md not met.

Supporting controls: if the trace-mean probe score (which cannot rank within a trace) reaches most of the pooled AUC, the pooled signal is between-problem; if the within-trace AUC does not beat chunk position (later chunks are more often right), the within-trace signal is a position effect.
